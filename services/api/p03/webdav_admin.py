import json
import os
from urllib.parse import urlsplit
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from psycopg.errors import LockNotAvailable, UniqueViolation

from p03.config import Principal, Settings
from p03.db import connect
from p03.intake import IntakeError
from p03.webdav import (
    Credential,
    IncompleteSnapshot,
    Provider,
    canonical_url,
    lock_collection,
    reconcile,
)


def _admin(principal: Principal):
    if not principal.can_ingest:
        raise IntakeError(403)


def _cipher() -> Fernet | None:
    key = os.getenv("AIGNITE_WEBDAV_ENCRYPTION_KEY")
    if key:
        try:
            return Fernet(key)
        except ValueError:
            pass
    return None


def _origins() -> set[str]:
    return {
        origin.strip().rstrip("/")
        for origin in os.getenv("AIGNITE_WEBDAV_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    }


def _provider(workspace: str, url: str, data: dict) -> Provider:
    try:
        collection = canonical_url(url)
        parsed = urlsplit(collection)
        if (
            not collection.endswith("/")
            or f"{parsed.scheme}://{parsed.netloc}" not in _origins()
        ):
            raise ValueError
        reader_ids = ("engineering", "support") if workspace == "demo" else (workspace,)
        accounts = [Credential(**data["inventory"]), Credential(**data["reader"])]
        if len(reader_ids) == 2:
            accounts.append(Credential(**data["support_reader"]))
        elif data.get("support_reader") is not None:
            raise ValueError
        if len({item.user for item in accounts}) != len(accounts):
            raise ValueError
        if any(
            not item.user.strip()
            or ":" in item.user
            or not item.password
            or any(
                ord(char) < 32 or ord(char) == 127 for char in item.user + item.password
            )
            for item in accounts
        ):
            raise ValueError
        return Provider(
            collection, accounts[0], dict(zip(reader_ids, accounts[1:], strict=True))
        )
    except (TypeError, ValueError, KeyError):
        raise IntakeError(422) from None


def status(settings: Settings, principal: Principal) -> dict:
    _admin(principal)
    with connect(settings) as conn:
        current = conn.execute(
            "SELECT collection FROM webdav_connectors WHERE workspace = %s",
            (principal.workspace,),
        ).fetchone()
        runs = conn.execute(
            """
            SELECT id, operation, status, created_at, finished_at FROM webdav_runs
            WHERE workspace = %s ORDER BY created_at DESC, id DESC LIMIT 10
            """,
            (principal.workspace,),
        ).fetchall()
    return {
        "available": bool(_cipher() and _origins()),
        "collection": current["collection"] if current else None,
        "requires_support_reader": principal.workspace == "demo",
        "runs": runs,
    }


def save(
    settings: Settings, principal: Principal, collection: str, credentials: dict
) -> dict:
    _admin(principal)
    cipher = _cipher()
    if cipher is None or not _origins():
        raise IntakeError(503)
    provider = _provider(principal.workspace, collection, credentials)
    encrypted = cipher.encrypt(json.dumps(credentials).encode())
    try:
        with connect(settings) as conn:
            current = conn.execute(
                "SELECT collection FROM webdav_connectors WHERE workspace = %s FOR UPDATE NOWAIT",
                (principal.workspace,),
            ).fetchone()
            if (
                current
                and conn.execute(
                    "SELECT 1 FROM webdav_runs WHERE workspace = %s AND status = 'queued'",
                    (principal.workspace,),
                ).fetchone()
            ):
                raise IntakeError(409)
            if current:
                old = Provider(
                    current["collection"], provider.inventory, provider.readers
                )
                lock_collection(conn, principal.workspace, old.family)
                conn.execute(
                    """
                    DELETE FROM document_grants g USING documents d
                    WHERE g.document_id = d.id AND d.workspace = %s AND d.family = %s
                    """,
                    (principal.workspace, old.family),
                )
                conn.execute(
                    """
                    UPDATE webdav_connectors SET collection = %s, encrypted_credentials = %s,
                        updated_at = clock_timestamp() WHERE workspace = %s
                    """,
                    (provider.collection, encrypted, principal.workspace),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO webdav_connectors (workspace, collection, encrypted_credentials)
                    VALUES (%s, %s, %s)
                    """,
                    (principal.workspace, provider.collection, encrypted),
                )
    except (LockNotAvailable, UniqueViolation):
        raise IntakeError(409) from None
    return status(settings, principal)


def queue_run(settings: Settings, principal: Principal, operation: str) -> dict:
    _admin(principal)
    if not _cipher() or not _origins():
        raise IntakeError(503)
    try:
        with connect(settings) as conn:
            current = conn.execute(
                "SELECT 1 FROM webdav_connectors WHERE workspace = %s FOR UPDATE NOWAIT",
                (principal.workspace,),
            ).fetchone()
            if current is None:
                raise IntakeError(404)
            run = conn.execute(
                """
                INSERT INTO webdav_runs (id, workspace, operation) VALUES (%s, %s, %s)
                RETURNING id, operation, status, created_at, finished_at
                """,
                (uuid4(), principal.workspace, operation),
            ).fetchone()
    except (LockNotAvailable, UniqueViolation):
        raise IntakeError(409) from None
    return run


def process_one(settings: Settings) -> bool:
    cipher = _cipher()
    if cipher is None or not _origins():
        return False
    with connect(settings) as conn:
        run = conn.execute(
            """
            SELECT r.id, r.workspace, r.operation, c.collection, c.encrypted_credentials
            FROM webdav_runs r JOIN webdav_connectors c USING (workspace)
            WHERE r.status = 'queued'
            ORDER BY r.created_at, r.id LIMIT 1 FOR UPDATE OF c, r SKIP LOCKED
            """
        ).fetchone()
        if run is None:
            return False
        try:
            data = json.loads(cipher.decrypt(bytes(run["encrypted_credentials"])))
            provider = _provider(run["workspace"], run["collection"], data)
            if run["operation"] == "test":
                for url in sorted(provider.inventory_urls()):
                    provider.read(url)
                result = True
            else:
                connector = Principal("webdav-connector", workspace=run["workspace"])
                result = reconcile(conn, settings, provider, connector)
        except (InvalidToken, IncompleteSnapshot, IntakeError, ValueError):
            result = False
        conn.execute(
            """
            UPDATE webdav_runs SET status = %s, finished_at = clock_timestamp()
            WHERE id = %s
            """,
            ("succeeded" if result else "failed", run["id"]),
        )
        return True
