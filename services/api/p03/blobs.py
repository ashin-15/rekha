import os
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile


def path_for(root: Path, digest: str) -> Path:
    return root / digest[:2] / digest


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(root: Path, digest: str, data: bytes) -> None:
    destination = path_for(root, digest)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    _sync_directory(root.parent)
    destination.parent.mkdir(mode=0o700, exist_ok=True)
    _sync_directory(root)
    if not destination.exists():
        with NamedTemporaryFile(dir=destination.parent, delete_on_close=False) as tmp:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            try:
                os.link(tmp.name, destination)
            except FileExistsError:
                pass
    _sync_directory(destination.parent)


def read(root: Path, digest: str) -> bytes:
    data = path_for(root, digest).read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("Source content failed its integrity check")
    return data


def delete(root: Path, digest: str) -> None:
    target = path_for(root, digest)
    try:
        target.unlink()
    except FileNotFoundError:
        return
    _sync_directory(target.parent)
