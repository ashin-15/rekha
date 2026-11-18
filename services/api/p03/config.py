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

    @classmethod
    def from_env(cls) -> "Settings":
        engineering = os.getenv("AIGNITE_ENGINEERING_CREDENTIAL", "")
        support = os.getenv("AIGNITE_SUPPORT_CREDENTIAL", "")
        if engineering and engineering == support:
            raise ValueError("Demo session credentials must be distinct")
        return cls(
            database_url=os.getenv("DATABASE_URL", ""),
            source_storage=Path(os.getenv("SOURCE_STORAGE_DIR", "./private/uploads")),
            engineering_credential=engineering,
            support_credential=support,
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
