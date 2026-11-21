import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path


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

    def __post_init__(self) -> None:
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
        return None
