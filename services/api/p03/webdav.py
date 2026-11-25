"""Poll a configured, authoritative WebDAV Markdown collection."""

import argparse
import base64
import logging
import math
import os
import re
import time
from dataclasses import dataclass, field, replace
from hashlib import sha256
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import UUID, uuid4
from xml.etree import ElementTree

import psycopg
from psycopg.rows import DictRow

from p03 import blobs
from p03.config import Principal, Settings
from p03.db import connect
from p03.deletion import enqueue_deletion
from p03.intake import MAX_UPLOAD_BYTES, IntakeError, Source, parse_upload
from p03.jobs import enqueue_version

LOGGER = logging.getLogger(__name__)
PILOT = Principal("webdav-connector")
DAV = "{DAV:}"
MAX_ENTRIES = 100
PROPFIND = b'<propfind xmlns="DAV:"><prop><resourcetype/></prop></propfind>'


class IncompleteSnapshot(Exception):
    """The provider response cannot establish inventory, access, or content."""


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Credential:
    user: str
    password: str = field(repr=False)

    @property
    def authorization(self) -> str:
        value = base64.b64encode(f"{self.user}:{self.password}".encode()).decode()
        return f"Basic {value}"


def canonical_url(value: str) -> str:
    if (
        any(char.isspace() or ord(char) < 32 for char in value)
        or "?" in value
        or "#" in value
        or re.search(r"%(?![0-9a-fA-F]{2})", value)
    ):
        raise ValueError("Invalid WebDAV URL")
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"https", "http"}
        or not parsed.hostname
        or parsed.username is not None
        or (parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "::1"})
        or not parsed.path.startswith("/")
    ):
        raise ValueError("Invalid WebDAV URL")
    default_port = 443 if parsed.scheme == "https" else 80
    host = parsed.hostname
    if not re.fullmatch(r"[a-zA-Z0-9.:-]+", host):
        raise ValueError("Invalid WebDAV host")
    if ":" in host:
        host = f"[{host}]"
    port = f":{parsed.port}" if parsed.port not in (None, default_port) else ""
    segments = [unquote(segment, errors="strict") for segment in parsed.path.split("/")]
    if any(
        segment in {".", ".."}
        or "/" in segment
        or "\\" in segment
        or any(ord(char) < 32 or ord(char) == 127 for char in segment)
        for segment in segments
    ) or any(not segment for segment in segments[1:-1]):
        raise ValueError("Invalid WebDAV path")
    path = "/".join(quote(segment, safe="") for segment in segments)
    return f"{parsed.scheme}://{host}{port}{path}"


@dataclass(frozen=True)
class Provider:
    collection: str
    inventory: Credential = field(repr=False)
    readers: dict[str, Credential] = field(repr=False)

    @classmethod
    def from_env(cls) -> "Provider":
        collection = canonical_url(os.environ["AIGNITE_WEBDAV_URL"])
        if not collection.endswith("/"):
            raise ValueError("WebDAV collection URL requires a trailing slash")

        def load(role: str) -> Credential:
            prefix = f"AIGNITE_WEBDAV_{role}"
            user = os.environ[f"{prefix}_USER"]
            password = os.environ[f"{prefix}_PASSWORD"]
            if not user or ":" in user or not password:
                raise ValueError("Invalid WebDAV Basic credentials")
            return Credential(user, password)

        inventory = load("INVENTORY")
        readers = {role: load(role.upper()) for role in ("engineering", "support")}
        if len({inventory.user, *(reader.user for reader in readers.values())}) != 3:
            raise ValueError("WebDAV accounts must be distinct")
        return cls(collection, inventory, readers)

    @property
    def family(self) -> str:
        return f"webdav:{sha256(self.collection.encode()).hexdigest()}"

    def request(
        self, method: str, url: str, credential: Credential
    ) -> tuple[int, bytes]:
        request = Request(
            url,
            data=PROPFIND if method == "PROPFIND" else None,
            headers={
                "Authorization": credential.authorization,
                "Accept-Encoding": "identity",
                "Cache-Control": "no-cache, no-store",
            },
            method=method,
        )
        if method == "PROPFIND":
            request.add_header("Depth", "1")
            request.add_header("Content-Type", "application/xml; charset=utf-8")
        try:
            with build_opener(ProxyHandler({}), RejectRedirects()).open(
                request, timeout=5
            ) as response:
                expected = 207 if method == "PROPFIND" else 200
                if (
                    response.status != expected
                    or response.headers.get("Content-Encoding", "identity")
                    != "identity"
                    or "Content-Range" in response.headers
                    or (method == "PROPFIND" and "Link" in response.headers)
                ):
                    raise IncompleteSnapshot
                body = response.read(MAX_UPLOAD_BYTES + 1)
                declared = response.headers.get_all("Content-Length", [])
                if len(body) > MAX_UPLOAD_BYTES or (
                    declared and declared != [str(len(body))]
                ):
                    raise IncompleteSnapshot
                return response.status, body
        except HTTPError as error:
            with error:
                if method == "GET" and error.code in {403, 404}:
                    return error.code, b""
            raise IncompleteSnapshot from None
        except (URLError, HTTPException, OSError, ValueError):
            raise IncompleteSnapshot from None

    def inventory_urls(self) -> set[str]:
        _, raw = self.request("PROPFIND", self.collection, self.inventory)
        try:
            text = raw.decode("utf-8")
            if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text, re.IGNORECASE):
                raise IncompleteSnapshot
            root = ElementTree.fromstring(text)
            if root.tag != f"{DAV}multistatus" or len(root) > MAX_ENTRIES + 2:
                raise IncompleteSnapshot
            seen = set()
            markdown = set()
            for entry in root:
                if entry.tag == f"{DAV}responsedescription":
                    continue
                hrefs = entry.findall(f"{DAV}href")
                if (
                    entry.tag != f"{DAV}response"
                    or len(hrefs) != 1
                    or not hrefs[0].text
                    or entry.find(f"{DAV}status") is not None
                    or entry.find(f"{DAV}error") is not None
                ):
                    raise IncompleteSnapshot
                href = hrefs[0].text
                if href.startswith("/") and not href.startswith("//"):
                    base = urlsplit(self.collection)
                    href = f"{base.scheme}://{base.netloc}{href}"
                url = canonical_url(href)
                types = entry.findall(f"{DAV}propstat/{DAV}prop/{DAV}resourcetype")
                if (
                    not url.startswith(self.collection)
                    or url in seen
                    or len(types) != 1
                    or any(
                        len(item.findall(f"{DAV}status")) != 1
                        or item.find(f"{DAV}error") is not None
                        or not re.fullmatch(
                            r"HTTP/\d\.\d 200(?: .*)?",
                            item.findtext(f"{DAV}status", ""),
                        )
                        for item in entry.findall(f"{DAV}propstat")
                    )
                ):
                    raise IncompleteSnapshot
                seen.add(url)
                collection = types[0].find(f"{DAV}collection") is not None
                if url == self.collection:
                    if not collection:
                        raise IncompleteSnapshot
                    continue
                name = url[len(self.collection) :].removesuffix("/")
                if not name or "/" in name or (url.endswith("/") and not collection):
                    raise IncompleteSnapshot
                if not collection and unquote(name).lower().endswith(".md"):
                    markdown.add(url)
            if self.collection not in seen or len(seen) > MAX_ENTRIES + 1:
                raise IncompleteSnapshot
            return markdown
        except (ElementTree.ParseError, ValueError):
            raise IncompleteSnapshot from None

    def read(self, url: str) -> tuple[Source | None, set[str]]:
        grants = set()
        content = None
        for principal, reader in self.readers.items():
            status, body = self.request("GET", url, reader)
            if status == 200:
                if content is not None and content != body:
                    raise IncompleteSnapshot
                grants.add(principal)
                content = body
        if content is None:
            return None, grants
        try:
            sources, _ = parse_upload("markdown", source_key(url), content)
        except IntakeError:
            raise IncompleteSnapshot from None
        title = unquote(url.rsplit("/", 1)[1])[:200]
        return replace(
            sources[0], family=self.family, title=title, source_url=url
        ), grants


def source_key(url: str) -> str:
    return sha256(url.encode()).hexdigest()


def set_grants(
    conn: psycopg.Connection[DictRow], document_id: UUID, grants: set[str]
) -> int:
    removed = conn.execute(
        "DELETE FROM document_grants WHERE document_id = %s AND principal_id <> ALL(%s)",
        (document_id, sorted(grants)),
    ).rowcount
    added = conn.execute(
        """
        INSERT INTO document_grants (document_id, principal_id)
        SELECT %s, unnest(%s::text[]) ON CONFLICT DO NOTHING
        """,
        (document_id, sorted(grants)),
    ).rowcount
    return removed + added


def apply_source(
    conn: psycopg.Connection[DictRow],
    settings: Settings,
    document_id: UUID,
    source: Source,
    digest: str,
    principal: Principal,
) -> bool:
    version = conn.execute(
        """
        SELECT v.id, v.indexed_at, EXISTS (
            SELECT 1 FROM ingestion_items i WHERE i.version_id = v.id AND i.state = 'pending'
        ) AS queued
        FROM source_versions v WHERE v.document_id = %s AND v.content_hash = %s
        """,
        (document_id, digest),
    ).fetchone()
    if version is not None and (version["queued"] or version["indexed_at"]):
        version_id = version["id"]
        active = version_id if version["indexed_at"] else None
        queued = False
    else:
        blobs.put(settings.source_storage, digest, source.raw)
        job_id = uuid4()
        conn.execute(
            "INSERT INTO ingestion_jobs (id, workspace, principal_id) VALUES (%s, %s, %s)",
            (job_id, principal.workspace, principal.id),
        )
        version_id = enqueue_version(conn, job_id, document_id, source, digest)
        active = None
        queued = True
    conn.execute(
        """
        UPDATE documents SET desired_version_id = %s, active_version_id = %s
        WHERE id = %s AND (desired_version_id, active_version_id) IS DISTINCT FROM (%s, %s)
        """,
        (version_id, active, document_id, version_id, active),
    )
    return queued


def poll(settings: Settings, provider: Provider) -> bool:
    """Reconcile the operator-configured pilot."""
    with connect(settings) as conn:
        return reconcile(conn, settings, provider, PILOT)


def lock_collection(conn: psycopg.Connection[DictRow], workspace: str, family: str):
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (workspace, family)
    )


def reconcile(
    conn: psycopg.Connection[DictRow],
    settings: Settings,
    provider: Provider,
    principal: Principal,
) -> bool:
    """Reconcile an authoritative snapshot within the caller's transaction."""
    lock_collection(conn, principal.workspace, provider.family)
    try:
        urls = provider.inventory_urls()
    except IncompleteSnapshot:
        conn.execute(
            """
            DELETE FROM document_grants g USING documents d
            WHERE g.document_id = d.id AND d.workspace = %s AND d.family = %s
            """,
            (principal.workspace, provider.family),
        )
        LOGGER.warning("WebDAV inventory uncertain. Collection grants withdrawn.")
        return False

    snapshot = {}
    uncertain = 0
    for url in sorted(urls):
        try:
            source, grants = provider.read(url)
        except IncompleteSnapshot:
            source, grants = None, set()
            uncertain += 1
        snapshot[source_key(url)] = (
            source,
            grants,
            source.content_hash if source else None,
        )
    for digest in sorted({row[2] for row in snapshot.values() if row[2] is not None}):
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (digest,))

    documents = {
        row["source_key"]: row["id"]
        for row in conn.execute(
            """
            SELECT id, source_key FROM documents
            WHERE workspace = %s AND family = %s AND deleted_at IS NULL
            ORDER BY source_key FOR UPDATE
            """,
            (principal.workspace, provider.family),
        )
    }
    removed = 0
    for key in documents.keys() - snapshot.keys():
        enqueue_deletion(conn, principal, documents[key])
        removed += 1

    queued = changed_grants = 0
    for key, (source, grants, digest) in snapshot.items():
        document_id = documents.get(key)
        if document_id is None and source is not None:
            created = conn.execute(
                """
                INSERT INTO documents (id, workspace, family, source_key)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (workspace, family, source_key) DO NOTHING RETURNING id
                """,
                (uuid4(), principal.workspace, provider.family, key),
            ).fetchone()
            if created is None:
                # The cleanup worker still owns the tombstone. Retry next poll.
                continue
            document_id = created["id"]
        if document_id is None:
            continue
        if source is not None and digest is not None:
            try:
                queued += apply_source(
                    conn, settings, document_id, source, digest, principal
                )
            except OSError:
                # Failing storage must never retain an unconfirmed grant.
                grants = set()
                uncertain += 1
        changed_grants += set_grants(conn, document_id, grants)
    LOGGER.info(
        "WebDAV poll committed (queued=%s, changed_grants=%s, removed=%s, uncertain=%s)",
        queued,
        changed_grants,
        removed,
        uncertain,
    )
    return uncertain == 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync a read-only WebDAV collection")
    parser.add_argument("--interval-seconds", type=float)
    interval = parser.parse_args().interval_seconds
    if interval is not None and (not math.isfinite(interval) or interval <= 0):
        parser.error("--interval-seconds must be finite and positive")
    logging.basicConfig(level=logging.INFO)
    try:
        settings = Settings.from_env()
        provider = Provider.from_env()
    except (ValueError, KeyError):
        LOGGER.error("Invalid WebDAV or Aignite settings")
        return 1
    while True:
        try:
            result = poll(settings, provider)
        except (psycopg.Error, OSError):
            LOGGER.error("WebDAV reconciliation could not be committed")
            result = False
        if interval is None:
            return 0 if result else 1
        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
