"""Bounded opaque object storage for task environments.

The caller selects an operator-owned private directory and trusted task ID.
No network, unpacking, executable files or peer-provided filesystem paths.
"""

import fcntl
import hashlib
import os
import re
import stat
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


class ObjectError(ValueError):
    """Safe to include in a receipt: never interpolate a path or user input."""


def checked(chunks, sha512):
    """Optionally check a second, registry-supplied pin before accepting EOF."""
    if sha512 is None:
        yield from chunks
        return
    hasher = hashlib.sha512()
    for chunk in chunks:
        hasher.update(chunk)
        yield chunk
    if hasher.digest() != sha512:
        raise ObjectError("SHA-512 mismatch")


class Store:
    def __init__(self, root: Path, task: str, *, object_limit: int, task_limit: int):
        if not re.fullmatch(r"[a-f0-9]{32}", task):
            raise ValueError("Invalid task")
        if not 0 < object_limit <= task_limit:
            raise ValueError("Invalid storage limits")
        self.task = task
        self.limit = object_limit
        self.quota = task_limit
        self.path = root / task
        self.path.mkdir(mode=0o700, exist_ok=True)
        if self.path.is_symlink() or not self.path.is_dir():
            raise ValueError("Expected a private task directory")

    @contextmanager
    def locked(self, *, active=None):
        # One staged object per task; even independent processes share this lock.
        fd = os.open(self.path, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            if active is None:
                fcntl.flock(fd, fcntl.LOCK_EX)
            else:
                while active():
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        time.sleep(0.2)
                else:
                    raise TimeoutError
            for partial in self.path.glob(".pending-*"):
                partial.unlink()
            yield
        finally:
            os.close(fd)

    def target(self, digest):
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Invalid object ID")
        return self.path / digest

    @contextmanager
    def verified(self, digest, *, sha512=None):
        """Pin a private immutable object through transfer, even across unlink."""
        fd = os.open(self.target(digest), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= self.limit:
                raise ObjectError("Object integrity check failed")
            hasher = hashlib.sha256()
            for chunk in checked(iter(lambda: f.read(65536), b""), sha512):
                hasher.update(chunk)
            if hasher.hexdigest() != digest:
                raise ObjectError("Object integrity check failed")
            f.seek(0)
            yield f, info.st_size

    def read(self, digest):
        with self.verified(digest) as (f, size):
            return f.read(size)

    def put(self, digest, chunks):
        """Verify a stream before atomic publication. A hit never opens the source."""
        with self.locked():
            if self.target(digest).exists():
                with self.verified(digest):
                    return False
            return self.ingest_locked(chunks, digest)["stored"]

    def remaining(self):
        return self.quota - sum(f.stat().st_size for f in self.path.iterdir())

    def ingest_locked(self, chunks, expected=None, *, sha512=None):
        """Consume to EOF (including transport checks) before publishing a digest."""
        remaining = min(self.limit, self.remaining())
        hashed = hashlib.sha256()
        with tempfile.NamedTemporaryFile(dir=self.path, prefix=".pending-") as f:
            for chunk in checked(chunks, sha512):
                if f.tell() + len(chunk) > remaining:
                    raise ObjectError("Object or task byte limit exceeded")
                f.write(chunk)
                hashed.update(chunk)
            digest = hashed.hexdigest()
            if not f.tell() or (expected and digest != expected):
                raise ObjectError("Empty object or SHA-256 mismatch; bytes discarded")
            path = self.target(digest)
            created = not path.exists()
            if created:
                f.flush()
                os.fsync(f.fileno())
                os.link(f.name, path)
            else:
                with self.verified(digest):
                    pass
            return dict(sha256=digest, size=f.tell(), stored=created)

    def remove(self, digest):
        with self.locked():
            self.target(digest).unlink(missing_ok=True)


@dataclass(frozen=True)
class Installation:
    """Trusted receipt for one sealed prefix; never accept a receipt from a guest."""

    task: str
    image: str
    recipe: tuple[str, ...]
    inputs: tuple[str, ...]
    digest: str

    def load(self, store, image):
        if self.task != store.task or self.image != image:
            raise ValueError("Installation belongs to another task or runner")
        return store.read(self.digest)
