"""Run only in a disposable job. Transfer a prefix, never a checkout.

A record is a length-prefixed UTF-8 path, executable bit, size and raw bytes.
No unpacker, compression, links, special files or peer-provided mode bits.
"""

import os
import stat
import struct
import sys
from pathlib import Path

PREFIX = Path("/tmp/smat-tools")
MAX_PATH = 256
MAX_FILES = 32768
MAX_BYTES = 320 * 1024 * 1024
HEADER = struct.Struct("!HBI")
MAGIC = b"SMAT-prefix-1\n"
MAX_ENCODED = MAX_BYTES + MAX_FILES * (MAX_PATH + HEADER.size) + len(MAGIC) + HEADER.size


def check(name, count, total):
    if count > MAX_FILES or total > MAX_BYTES:
        raise ValueError("Installed environment exceeds limits")
    if (
        len(name.encode()) > MAX_PATH
        or any(p in ("", ".", "..") for p in name.split("/"))
        or "\\" in name
        or not name.isprintable()
    ):
        raise ValueError("Invalid environment path")


def freeze(root, output):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Missing installation prefix")
    output.write(MAGIC)
    count = total = 0

    def fail(exc):
        raise exc

    for base, dirs, files, fd in os.fwalk(root, onerror=fail):
        dirs.sort()
        for entry in dirs:
            info = os.stat(entry, dir_fd=fd, follow_symlinks=False)
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError("Only ordinary directories can be retained")
        for entry in sorted(files):
            name = (Path(base) / entry).relative_to(root).as_posix()
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(entry, flags, dir_fd=fd), "rb") as f:
                info = os.fstat(f.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError("Only ordinary files can be retained")
                count += 1
                total += info.st_size
                check(name, count, total)
                path = name.encode()
                executable = bool(info.st_mode & 0o100)
                output.write(HEADER.pack(len(path), executable, info.st_size))
                output.write(path)
                copy(f, output, info.st_size)
    if not count:
        raise ValueError("Empty installation")
    output.write(HEADER.pack(0, 0, 0))


def exact(stream, length):
    data = stream.read(length)
    if len(data) != length:
        raise ValueError("Truncated environment")
    return data


def copy(source, output, length):
    while length:
        chunk = exact(source, min(length, 65536))
        output.write(chunk)
        length -= len(chunk)


def restore(root, source):
    if exact(source, len(MAGIC)) != MAGIC:
        raise ValueError("Unknown environment format")
    root.mkdir(mode=0o700)
    count = total = 0
    while True:
        length, executable, size = HEADER.unpack(exact(source, HEADER.size))
        if not length:
            if not count or executable or size or source.read(1):
                raise ValueError("Invalid environment terminator")
            return
        if length > MAX_PATH or executable > 1:
            raise ValueError("Invalid environment entry")
        name = exact(source, length).decode()
        count += 1
        total += size
        check(name, count, total)
        dest = root / name
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with dest.open("xb") as out:
            copy(source, out, size)
        dest.chmod(0o700 if executable else 0o600)


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        freeze(PREFIX, sys.stdout.buffer)
    elif sys.argv[1:] == ["restore"]:
        restore(PREFIX, sys.stdin.buffer)
    else:
        raise SystemExit("Expected freeze or restore")
