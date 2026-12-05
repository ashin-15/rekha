"""Workspace-owned Gemini credentials and bounded server-side inference."""

import hmac
import json
import logging
import os
import re
from collections import Counter
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from http.client import HTTPException, HTTPSConnection
from threading import Lock
from time import monotonic
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken

from p03.config import Principal, Settings
from p03.db import connect
from p03.intake import IntakeError

LOGGER = logging.getLogger("uvicorn.error.gemini")
MAX_KEYS = 8
DEFAULT_MODEL = "gemini-3.6-flash"
TOTAL_TIMEOUT = 60
FIRST_ATTEMPT_TIMEOUT = 50
MAX_RESPONSE = 65536
_LOCK = Lock()
_WORKSPACE_CALLS: Counter[str] = Counter()
_KEY_CALLS: Counter[UUID] = Counter()
_COOLDOWNS: dict[tuple[str, str], float] = {}
_CURSOR = 0
_INVALID_DEPLOYMENT_KEYS: set[UUID] = set()


class Unavailable(Exception):
    """A temporary provider or configuration failure."""


class InvalidKey(Unavailable):
    pass


class RateLimited(Unavailable):
    def __init__(self, retry_after: float):
        self.retry_after = retry_after


class ProviderRejected(Unavailable):
    """Provider rejected the request for a reason another key cannot fix."""


class Blocked(Exception):
    """A provider safety decision. Do not retry with another key."""


@dataclass(frozen=True)
class Configuration:
    cipher: Fernet = field(repr=False)
    model: str

    @classmethod
    def from_env(cls):
        if os.getenv("AIGNITE_GEMINI_AVAILABLE") != "true":
            return None
        model = os.getenv("AIGNITE_GEMINI_MODEL", DEFAULT_MODEL)
        if not re.fullmatch(r"gemini-[a-z0-9.-]{1,80}", model):
            return None
        try:
            return cls(Fernet(os.getenv("AIGNITE_GEMINI_ENCRYPTION_KEY", "")), model)
        except ValueError:
            return None


def deployment_keys() -> list[dict]:
    if (
        os.getenv("AIGNITE_GEMINI_AVAILABLE") != "true"
        or os.getenv("AIGNITE_GEMINI_DEPLOYMENT_PAID_CONFIRMED") != "true"
    ):
        return []
    configured = set()
    rows = []
    for slot in (1, 2):
        key = os.getenv(f"GEMINI_API_KEY{slot}", "").strip()
        if key in configured or not re.fullmatch(r"AQ\.[A-Za-z0-9._-]{1,2045}", key):
            continue
        configured.add(key)
        project = os.getenv(f"GEMINI_PROJECT_NUMBER{slot}", "")
        rows.append(
            {
                "id": UUID(int=slot),
                "project_number": f"gemini:{project}"
                if project.isascii() and project.isdecimal()
                else "gemini",
                "secret": key.encode("ascii"),
                "deployment": True,
            }
        )
    # An unidentified key may share quota with either known project.
    if any(row["project_number"] == "gemini" for row in rows):
        for row in rows:
            row["project_number"] = "gemini"
    return rows


def _quota_group(workspace: str, row: dict) -> tuple[str, str]:
    return ("" if row.get("deployment") else workspace, row["project_number"])


def is_owner(principal: Principal) -> bool:
    return (
        principal.can_ingest
        and principal.workspace == principal.id
        and principal.id.startswith("account-")
    )


def require_owner(principal: Principal) -> None:
    if not is_owner(principal):
        raise IntakeError(403)


def _settings_row(conn, workspace: str, *, lock: bool = False):
    if lock:
        conn.execute(
            "INSERT INTO workspace_gemini_settings (workspace) VALUES (%s) ON CONFLICT DO NOTHING",
            (workspace,),
        )
    query = (
        "SELECT enabled, revision FROM workspace_gemini_settings WHERE workspace = %s"
    )
    return conn.execute(
        query + (" FOR UPDATE" if lock else ""), (workspace,)
    ).fetchone()


def _keys(conn, workspace: str):
    return conn.execute(
        """
        SELECT id, label, project_number, health, tested_model, encrypted_key
        FROM workspace_gemini_keys WHERE workspace = %s ORDER BY id
        """,
        (workspace,),
    ).fetchall()


def status(settings: Settings, principal: Principal) -> dict:
    require_owner(principal)
    config = Configuration.from_env()
    with connect(settings) as conn, conn.transaction():
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        row = _settings_row(conn, principal.workspace)
        keys = _keys(conn, principal.workspace)
    return {
        "available": config is not None,
        "enabled": bool(row and row["enabled"]),
        "keys": [
            {
                "id": str(key["id"]),
                "label": key["label"],
                "project_number": key["project_number"],
                "health": (
                    "untested"
                    if config and key["tested_model"] != config.model
                    else key["health"]
                ),
            }
            for key in keys
        ],
    }


def _require_configuration() -> Configuration:
    config = Configuration.from_env()
    if config is None:
        raise IntakeError(503)
    return config


def _decrypt(config: Configuration, row) -> bytes:
    try:
        return config.cipher.decrypt(bytes(row["encrypted_key"]))
    except InvalidToken:
        raise Unavailable from None


def add_key(
    settings: Settings, principal: Principal, label: str, project_number: str, key: str
) -> dict:
    require_owner(principal)
    config = _require_configuration()
    secret = key.encode("ascii")
    with connect(settings) as conn:
        _settings_row(conn, principal.workspace, lock=True)
        keys = _keys(conn, principal.workspace)
        if len(keys) >= MAX_KEYS:
            raise IntakeError(409)
        try:
            if any(hmac.compare_digest(_decrypt(config, row), secret) for row in keys):
                raise IntakeError(409)
        except Unavailable:
            raise IntakeError(503) from None
        conn.execute(
            """
            INSERT INTO workspace_gemini_keys (id, workspace, label, project_number, encrypted_key)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                uuid4(),
                principal.workspace,
                label,
                project_number,
                config.cipher.encrypt(secret),
            ),
        )
    return status(settings, principal)


def set_enabled(settings: Settings, principal: Principal, enabled: bool) -> dict:
    require_owner(principal)
    config = _require_configuration() if enabled else None
    with connect(settings) as conn:
        _settings_row(conn, principal.workspace, lock=True)
        if config and not any(
            row["health"] == "healthy" and row["tested_model"] == config.model
            for row in _keys(conn, principal.workspace)
        ):
            raise IntakeError(409)
        conn.execute(
            """
            UPDATE workspace_gemini_settings SET enabled = %s, revision = revision + 1
            WHERE workspace = %s AND enabled <> %s
            """,
            (enabled, principal.workspace, enabled),
        )
    return status(settings, principal)


def remove_key(settings: Settings, principal: Principal, key_id: UUID) -> dict:
    require_owner(principal)
    config = Configuration.from_env()
    model = config.model if config else None
    with connect(settings) as conn:
        _settings_row(conn, principal.workspace, lock=True)
        deleted = conn.execute(
            "DELETE FROM workspace_gemini_keys WHERE workspace = %s AND id = %s",
            (principal.workspace, key_id),
        )
        if not deleted.rowcount:
            raise IntakeError(404)
        conn.execute(
            """
            UPDATE workspace_gemini_settings SET enabled = false, revision = revision + 1
            WHERE workspace = %s AND enabled AND NOT EXISTS (
                SELECT 1 FROM workspace_gemini_keys
                WHERE workspace = %s AND health = 'healthy'
                  AND (%s::text IS NULL OR tested_model = %s)
            )
            """,
            (principal.workspace, principal.workspace, model, model),
        )
    return status(settings, principal)


def _health(settings: Settings, workspace: str, key_id: UUID, model: str, health: str):
    with connect(settings) as conn:
        return conn.execute(
            """
            UPDATE workspace_gemini_keys SET health = %s, tested_model = %s
            WHERE workspace = %s AND id = %s
            """,
            (health, model, workspace, key_id),
        ).rowcount


def retry_seconds(value: str | None) -> float:
    if value:
        try:
            if value.isascii() and value.isdecimal():
                return float(min(int(value), 86400))
            when = parsedate_to_datetime(value)
            return min(86400, max(0, (when - datetime.now(UTC)).total_seconds()))
        except (TypeError, ValueError, OverflowError):
            pass
    return 30


def _generate(
    model: str, key: bytes, prompt: str, data: dict, schema: dict, timeout: float
):
    payload = json.dumps(
        {
            "systemInstruction": {"parts": [{"text": prompt}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": json.dumps(data, ensure_ascii=False)}],
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
                "maxOutputTokens": 768,
                "thinkingConfig": {"thinkingLevel": "LOW"},
            },
        }
    ).encode()
    deadline = monotonic() + timeout
    connection = HTTPSConnection("generativelanguage.googleapis.com", timeout=timeout)
    try:
        connection.connect()
        socket = connection.sock
        if socket is None:
            raise Unavailable

        def update_timeout():
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise Unavailable
            socket.settimeout(remaining)

        update_timeout()
        connection.request(
            "POST",
            f"/v1beta/models/{model}:generateContent",
            payload,
            {"Content-Type": "application/json", "x-goog-api-key": key},
        )
        update_timeout()
        with connection.getresponse() as response:
            if response.status in (401, 403):
                raise InvalidKey
            if response.status == 429:
                raise RateLimited(retry_seconds(response.getheader("Retry-After")))
            if response.status not in (200, 400):
                if 400 <= response.status < 500:
                    raise ProviderRejected
                raise Unavailable
            status = response.status
            raw = bytearray()
            while len(raw) <= MAX_RESPONSE:
                update_timeout()
                part = response.read1(min(8192, MAX_RESPONSE + 1 - len(raw)))
                if not part:
                    break
                raw.extend(part)
            if len(raw) > MAX_RESPONSE or monotonic() > deadline:
                raise Unavailable
        body = json.loads(raw)
        if status == 400:
            error = body.get("error") or {}
            if any(
                isinstance(detail, dict) and detail.get("reason") == "API_KEY_INVALID"
                for detail in error.get("details", [])
            ):
                raise InvalidKey
            raise ProviderRejected
        if body.get("promptFeedback", {}).get("blockReason"):
            raise Blocked
        (candidate,) = body["candidates"]
        reason = candidate.get("finishReason")
        if reason in {
            "SAFETY",
            "BLOCKLIST",
            "PROHIBITED_CONTENT",
            "RECITATION",
            "SPII",
        }:
            raise Blocked
        if reason != "STOP":
            raise Unavailable
        parts = candidate["content"]["parts"]
        result = json.loads(
            "".join(item["text"] for item in parts if not item.get("thought"))
        )
        usage = body.get("usageMetadata") or {}
        return result, {
            key: usage[key]
            for key in ("promptTokenCount", "candidatesTokenCount", "totalTokenCount")
            if type(usage.get(key)) is int and usage[key] >= 0
        }
    except (
        AttributeError,
        KeyError,
        TypeError,
        ValueError,
        OSError,
        HTTPException,
        RecursionError,
    ):
        raise Unavailable from None
    finally:
        connection.close()


@contextmanager
def _reserve(workspace: str, candidates: list[dict]):
    global _CURSOR
    with _LOCK:
        now = monotonic()
        for group in [group for group, until in _COOLDOWNS.items() if until <= now]:
            del _COOLDOWNS[group]
        eligible = [
            row
            for row in candidates
            if _quota_group(workspace, row) not in _COOLDOWNS
            and row["id"] not in _INVALID_DEPLOYMENT_KEYS
        ]
        if (
            sum(_WORKSPACE_CALLS.values()) >= 8
            or _WORKSPACE_CALLS[workspace] >= 2
            or not eligible
        ):
            raise Unavailable
        fewest = min(_KEY_CALLS[row["id"]] for row in eligible)
        least_busy = [row for row in eligible if _KEY_CALLS[row["id"]] == fewest]
        selected = least_busy[_CURSOR % len(least_busy)]
        _CURSOR += 1
        _KEY_CALLS[selected["id"]] += 1
        _WORKSPACE_CALLS[workspace] += 1
    try:
        yield selected
    except RateLimited as error:
        with _LOCK:
            group = _quota_group(workspace, selected)
            _COOLDOWNS[group] = max(
                _COOLDOWNS.get(group, 0), monotonic() + error.retry_after
            )
        raise
    finally:
        with _LOCK:
            for counters, key in (
                (_KEY_CALLS, selected["id"]),
                (_WORKSPACE_CALLS, workspace),
            ):
                counters[key] -= 1
                if not counters[key]:
                    del counters[key]


def reserve_groq(workspace: str):
    # The deployment Groq key uses the same process and workspace concurrency limits.
    return _reserve(
        workspace, [{"id": UUID(int=0), "project_number": "groq", "deployment": True}]
    )


def test_key(settings: Settings, principal: Principal, key_id: UUID) -> dict:
    require_owner(principal)
    config = _require_configuration()
    workspace = principal.workspace
    with connect(settings) as conn:
        row = next((row for row in _keys(conn, workspace) if row["id"] == key_id), None)
    if row is None:
        raise IntakeError(404)
    try:
        with _reserve(workspace, [row]):
            try:
                result, _ = _generate(
                    config.model,
                    _decrypt(config, row),
                    "Return the requested integer ID.",
                    {"id": 1},
                    ids_schema(1),
                    TOTAL_TIMEOUT,
                )
                health = (
                    "healthy"
                    if parse_ids(result, 1, 1) == [1]
                    else "temporarily_unavailable"
                )
            except InvalidKey:
                health = "invalid"
            except RateLimited:
                health = "temporarily_unavailable"
                raise
            except (Unavailable, Blocked):
                health = "temporarily_unavailable"
    except RateLimited:
        pass
    except Unavailable:
        raise IntakeError(503) from None
    if not _health(settings, workspace, key_id, config.model, health):
        raise IntakeError(404)
    return status(settings, principal)


def ids_schema(limit: int) -> dict:
    return {
        "type": "object",
        "properties": {
            "ids": {"type": "array", "items": {"type": "integer"}, "maxItems": limit}
        },
        "required": ["ids"],
    }


def parse_ids(result: object, limit: int, choices: int) -> list[int] | None:
    if not isinstance(result, dict) or result.keys() != {"ids"}:
        return None
    ids = result["ids"]
    if not isinstance(ids, list) or len(ids) > limit:
        return None
    if not all(type(item) is int and 1 <= item <= choices for item in ids):
        return None
    return ids if len(set(ids)) == len(ids) else None


@dataclass(frozen=True)
class Pool:
    settings: Settings = field(repr=False)
    workspace: str
    revision: int | None
    config: Configuration = field(repr=False)

    @classmethod
    def for_workspace(cls, settings: Settings, principal: Principal):
        config = Configuration.from_env()
        if not config:
            return None
        if is_owner(principal):
            with connect(settings) as conn:
                row = _settings_row(conn, principal.workspace)
            if row and row["enabled"]:
                return cls(settings, principal.workspace, row["revision"], config)
        return (
            cls(settings, principal.workspace, None, config)
            if deployment_keys()
            else None
        )

    def still_enabled(self) -> bool:
        if self.revision is None:
            return bool(deployment_keys())
        with connect(self.settings) as conn:
            row = _settings_row(conn, self.workspace)
        return bool(row and row["enabled"] and row["revision"] == self.revision)

    def _candidates(self) -> list[dict]:
        if self.revision is None:
            return deployment_keys()
        with connect(self.settings) as conn:
            settings = _settings_row(conn, self.workspace)
            if (
                not settings
                or not settings["enabled"]
                or settings["revision"] != self.revision
            ):
                raise Unavailable
            return [
                row
                for row in _keys(conn, self.workspace)
                if row["health"] == "healthy"
                and row["tested_model"] == self.config.model
            ]

    def generate(
        self,
        prompt: str,
        data: dict,
        schema: dict,
        *,
        purpose: str,
        before_retry: Callable[[], None],
    ):
        start = monotonic()
        deadline = start + TOTAL_TIMEOUT
        status = "unavailable"
        usage = {}
        tried = set()
        limited_projects = set()
        try:
            for _ in range(2):
                keys = [
                    row
                    for row in self._candidates()
                    if row["id"] not in tried
                    and row["project_number"] not in limited_projects
                ]
                if tried and keys:
                    before_retry()
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise Unavailable
                try:
                    with _reserve(self.workspace, keys) as row:
                        tried.add(row["id"])
                        try:
                            result, usage = _generate(
                                self.config.model,
                                row["secret"]
                                if self.revision is None
                                else _decrypt(self.config, row),
                                prompt,
                                data,
                                schema,
                                min(remaining, FIRST_ATTEMPT_TIMEOUT),
                            )
                        except InvalidKey:
                            if self.revision is None:
                                with _LOCK:
                                    _INVALID_DEPLOYMENT_KEYS.add(row["id"])
                            else:
                                _health(
                                    self.settings,
                                    self.workspace,
                                    row["id"],
                                    self.config.model,
                                    "invalid",
                                )
                            continue
                except RateLimited:
                    limited_projects.add(row["project_number"])
                    continue
                except ProviderRejected:
                    raise
                except Unavailable:
                    continue
                status = "ok"
                return result, usage
            raise Unavailable
        except Blocked:
            status = "blocked"
            raise
        finally:
            LOGGER.info(
                "gemini purpose=%s model=%s status=%s attempts=%s duration_ms=%d usage=%s",
                purpose,
                self.config.model,
                status,
                len(tried),
                round((monotonic() - start) * 1000),
                usage,
            )
