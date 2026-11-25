import hmac
import os
import re
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path

WORKSPACE_SESSION = re.compile(
    r"workspace-v1\.(?P<namespace>[a-f0-9]{64})\.(?P<expiry>[0-9]{1,12})\.(?P<signature>[a-f0-9]{64})"
)
WORKSPACE_SESSION_SECONDS = 60


@dataclass(frozen=True)
class Principal:
    id: str
    workspace: str = "demo"
    can_ingest: bool = False


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)
    source_storage: Path
    engineering_credential: str = field(default="", repr=False)
    support_credential: str = field(default="", repr=False)
    semantic_enabled: bool = True
    embedding_model_path: str = ""
    embedding_batch_size: int = 16
    semantic_min_similarity: float = 0.35
    workspace_signing_secret: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        if (
            self.workspace_signing_secret
            and len(self.workspace_signing_secret.encode()) < 32
        ):
            raise ValueError(
                "AIGNITE_WORKSPACE_SIGNING_SECRET must contain at least 32 bytes"
            )
        if not 1 <= self.embedding_batch_size <= 128:
            raise ValueError("Embedding batch size must be between 1 and 128")
        if not 0 <= self.semantic_min_similarity <= 1:
            raise ValueError("Semantic minimum similarity must be between 0 and 1")

    @classmethod
    def from_env(cls) -> "Settings":
        engineering = os.getenv("AIGNITE_ENGINEERING_CREDENTIAL", "")
        support = os.getenv("AIGNITE_SUPPORT_CREDENTIAL", "")
        if engineering and engineering == support:
            raise ValueError("Demo session credentials must be distinct")
        semantic = os.getenv("AIGNITE_SEMANTIC_ENABLED", "true").lower()
        if semantic not in {"true", "false"}:
            raise ValueError("AIGNITE_SEMANTIC_ENABLED must be true or false")
        return cls(
            database_url=os.getenv("DATABASE_URL", ""),
            source_storage=Path(os.getenv("SOURCE_STORAGE_DIR", "./private/uploads")),
            engineering_credential=engineering,
            support_credential=support,
            workspace_signing_secret=os.getenv("AIGNITE_WORKSPACE_SIGNING_SECRET", ""),
            semantic_enabled=semantic == "true",
            embedding_model_path=os.getenv("AIGNITE_EMBEDDING_MODEL_PATH", ""),
            embedding_batch_size=int(os.getenv("AIGNITE_EMBEDDING_BATCH_SIZE", "16")),
            semantic_min_similarity=float(
                os.getenv("AIGNITE_SEMANTIC_MIN_SIMILARITY", "0.35")
            ),
        )

    def authenticate(self, credential: str) -> Principal | None:
        encoded = credential.encode("utf-8")
        if self.engineering_credential and secrets.compare_digest(
            encoded, self.engineering_credential.encode("utf-8")
        ):
            return Principal("engineering", can_ingest=True)
        if self.support_credential and secrets.compare_digest(
            encoded, self.support_credential.encode("utf-8")
        ):
            return Principal("support")
        if not self.workspace_signing_secret:
            return None

        claims = WORKSPACE_SESSION.fullmatch(credential)
        if claims is None:
            return None
        now = int(time.time())
        expiry = int(claims["expiry"])
        if not now < expiry <= now + WORKSPACE_SESSION_SECONDS:
            return None

        payload = credential.rsplit(".", 1)[0]
        signature = hmac.digest(
            self.workspace_signing_secret.encode(), payload.encode(), "sha256"
        ).hex()
        if not hmac.compare_digest(signature, claims["signature"]):
            return None
        workspace = f"account-{claims['namespace']}"
        return Principal(workspace, workspace=workspace, can_ingest=True)
