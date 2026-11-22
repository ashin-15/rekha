"""Local, offline embeddings. Model failures never expose input text in logs."""

import logging
import math
import time
from hashlib import sha256
from pathlib import Path
from threading import Lock

from p03.config import Settings

DIMENSIONS = 384
LOGGER = logging.getLogger(__name__)
_LOAD_LOCK = Lock()
_MODELS: dict[str, "LocalEmbeddings"] = {}
_FAILED: dict[str, float] = {}


def vector_literal(values) -> str:
    vector = [float(value) for value in values]
    if (
        len(vector) != DIMENSIONS
        or not all(math.isfinite(value) for value in vector)
        or not any(vector)
    ):
        raise ValueError("Expected a finite, nonzero 384-dimensional vector")
    return "[" + ",".join(str(value) for value in vector) + "]"


class LocalEmbeddings:
    def __init__(self, path: Path):
        from sentence_transformers import SentenceTransformer

        # Hash files, not the directory name: changing a model cannot silently
        # mix query and document embeddings. Provision immutable directories.
        digest = sha256(b"minilm:mean-token-windows-v1:384")
        files = sorted(
            p
            for p in path.rglob("*")
            if p.is_file()
            and not any(part.startswith(".") for part in p.relative_to(path).parts)
        )
        for file in files:
            digest.update(file.relative_to(path).as_posix().encode())
            with file.open("rb") as stream:
                while block := stream.read(1024 * 1024):
                    digest.update(block)
        self.model_id = digest.hexdigest()
        self.model = SentenceTransformer(
            str(path), device="cpu", local_files_only=True, trust_remote_code=False
        )
        dimension = (
            getattr(self.model, "get_embedding_dimension", None)
            or self.model.get_sentence_embedding_dimension
        )
        if dimension() != DIMENSIONS:
            raise ValueError("The embedding model must have 384 dimensions")
        self.lock = Lock()

    def encode(self, texts: list[str], batch_size: int) -> list[list[float] | None]:
        # Retain tails beyond MiniLM's token limit without changing citation spans.
        with self.lock:
            windows, groups = [], []
            width = self.model.max_seq_length - 2
            if width < 1:
                raise ValueError("Invalid model sequence length")
            for text in texts:
                tokens = self.model.tokenizer.encode(text, add_special_tokens=False)
                start = len(windows)
                for offset in range(0, len(tokens), width):
                    windows.append(
                        self.model.tokenizer.decode(tokens[offset : offset + width])
                    )
                groups.append((start, len(windows)))
            encoded = (
                self.model.encode(
                    windows,
                    batch_size=batch_size,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
                if windows
                else []
            )
            result = []
            for start, end in groups:
                if start == end:
                    result.append(None)
                    continue
                vector = [
                    sum(float(row[i]) for row in encoded[start:end]) / (end - start)
                    for i in range(DIMENSIONS)
                ]
                norm = math.sqrt(sum(value * value for value in vector))
                if not norm:
                    raise ValueError("Zero embedding")
                vector = [value / norm for value in vector]
                vector_literal(vector)
                result.append(vector)
            return result


def get_embedder(settings: Settings) -> LocalEmbeddings | None:
    if not settings.semantic_enabled or not settings.embedding_model_path:
        return None
    path = Path(settings.embedding_model_path).expanduser().resolve()
    key = str(path)
    with _LOAD_LOCK:
        if key in _MODELS:
            return _MODELS[key]
        if time.monotonic() - _FAILED.get(key, -math.inf) < 60:
            return None
        try:
            if not path.is_dir():
                raise FileNotFoundError("Local model directory is absent")
            model = LocalEmbeddings(path)
        except (ImportError, OSError, RuntimeError, ValueError, TypeError) as error:
            _FAILED[key] = time.monotonic()
            LOGGER.warning(
                "Local embeddings unavailable (%s); using lexical search",
                type(error).__name__,
            )
            return None
        _MODELS[key] = model
        return model
