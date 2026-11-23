import json
import re
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from p03 import catalog

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
SOURCE_KEY = re.compile(r"[A-Za-z0-9_-]{1,128}")
UTC_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z")

ERRORS = {
    "invalid_source": "The source record is invalid.",
    "duplicate_source_key": "The source key repeats an earlier record in this file.",
    "unsupported_source": "The source record type is unsupported.",
    "indexing_failed": "The source could not be indexed.",
}


class IntakeError(Exception):
    def __init__(self, status: int):
        self.status = status


class ExportRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    source_key: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    kind: Literal["ticket", "message"]
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=100_000)
    source_url: str | None = None
    source_updated_at: str | None = None

    @field_validator("source_url")
    @classmethod
    def http_url(cls, value: str | None) -> str | None:
        if value is not None:
            parsed = urlsplit(value)
            if (
                not value.startswith(("http://", "https://"))
                or not parsed.hostname
                or any(char.isspace() or ord(char) < 32 for char in value)
            ):
                raise ValueError("Expected an HTTP(S) URL")
            _ = parsed.port
        return value

    @field_validator("source_updated_at")
    @classmethod
    def timestamp(cls, value: str | None) -> str:
        if value is None or not UTC_TIMESTAMP.fullmatch(value):
            raise ValueError("Expected a UTC timestamp")
        datetime.fromisoformat(value)
        return value


@dataclass(frozen=True)
class Source:
    input_index: int
    family: str
    key: str
    format: str
    title: str
    raw: bytes
    source_url: str | None = None
    source_updated_at: str | None = None

    @property
    def content_hash(self) -> str:
        return sha256(self.raw).hexdigest()


def source_failure(index: int, code: str) -> dict:
    return {"input_index": index, "code": code, "message": ERRORS[code]}


def canonical_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def valid_text(text: str) -> bool:
    return "\0" not in text and bool(text.strip())


def _check_object(pairs: list[tuple[str, object]]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def _reject_constant(value: str) -> None:
    raise ValueError(f"Non-JSON constant: {value}")


def parse_upload(
    format: str, source_key: str | None, raw: bytes
) -> tuple[list[Source], list[dict]]:
    if len(raw) > MAX_UPLOAD_BYTES:
        raise IntakeError(413)
    if format not in {"markdown", "text", "export_json", catalog.FORMAT}:
        raise IntakeError(415)
    if raw.startswith(b"%PDF-"):
        raise IntakeError(415)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise IntakeError(422) from None

    if format == catalog.FORMAT:
        if source_key is not None or not valid_text(text):
            raise IntakeError(422)
        try:
            snapshot = catalog.parse(canonical_text(text))
        except catalog.InvalidYaml:
            raise IntakeError(400) from None
        except catalog.InvalidSnapshot:
            raise IntakeError(422) from None
        title = f"{snapshot.catalog} ({snapshot.environment})"
        return [Source(0, catalog.FORMAT, snapshot.source_key, format, title, raw)], []

    if format != "export_json":
        if source_key is None or not SOURCE_KEY.fullmatch(source_key):
            raise IntakeError(422)
        if not valid_text(text):
            raise IntakeError(422)
        return [Source(0, "file", source_key, format, source_key, raw)], []

    if source_key is not None:
        raise IntakeError(422)
    try:
        export = json.loads(
            text, object_pairs_hook=_check_object, parse_constant=_reject_constant
        )
    except (ValueError, RecursionError):
        raise IntakeError(400) from None
    if (
        not isinstance(export, dict)
        or export.keys() != {"version", "records"}
        or export["version"] != "1"
        or not isinstance(export["records"], list)
        or not 1 <= len(export["records"]) <= 50
    ):
        raise IntakeError(422)

    sources = []
    rejections = []
    seen = set()
    for index, row in enumerate(export["records"]):
        if (
            isinstance(row, dict)
            and "kind" in row
            and row["kind"]
            not in (
                "ticket",
                "message",
            )
        ):
            rejections.append(source_failure(index, "unsupported_source"))
            continue
        try:
            record = ExportRecord.model_validate(row)
            encoded = json.dumps(
                row, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
        except (ValidationError, UnicodeEncodeError):
            rejections.append(source_failure(index, "invalid_source"))
            continue
        if not valid_text(record.text) or not valid_text(record.title):
            rejections.append(source_failure(index, "invalid_source"))
            continue
        if record.source_url is not None and "\0" in record.source_url:
            rejections.append(source_failure(index, "invalid_source"))
            continue
        identity = (record.kind, record.source_key)
        if identity in seen:
            rejections.append(source_failure(index, "duplicate_source_key"))
            continue
        seen.add(identity)
        sources.append(
            Source(
                index,
                record.kind,
                record.source_key,
                format,
                record.title,
                encoded,
                record.source_url,
                record.source_updated_at,
            )
        )
    if not sources:
        raise IntakeError(422)
    return sources, rejections
