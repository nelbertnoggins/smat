"""Only runs in a disposable job container. No controller modules or credentials."""

import base64
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path("/tmp/task")


def git(*args, data=None):
    subprocess.run(["git", *args], input=data, check=True, stdout=subprocess.DEVNULL)


def setup(job):
    ROOT.mkdir()
    os.chdir(ROOT)
    if head := job["head"]:
        git(
            "init",
            "-b",
            "work",
            "--object-format=" + ("sha1" if len(head) == 40 else "sha256"),
        )
        git("index-pack", "--stdin", data=base64.b64decode(job["pack"]))
        if job["shallow"]:
            Path(".git/shallow").write_text(job["shallow"])
        for name, tip in job["refs"].items():
            git("update-ref", "refs/heads/" + name, tip)
        git("update-ref", "HEAD", head)
        git("read-tree", head)
    for name, (mode, content) in job["files"].items():
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = base64.b64decode(content)
        if mode == "120000":
            path.symlink_to(os.fsdecode(data))
        else:
            path.write_bytes(data)
            path.chmod(int(mode, 8) & 0o777)
    cwd = ROOT / job["cwd"]
    if not cwd.resolve(strict=True).is_relative_to(ROOT) or not cwd.is_dir():
        raise ValueError("Not a working directory")


def collect():
    # Untrusted even on success. Controller validates every returned path/byte.
    entries = {}
    for base, dirs, files in os.walk(ROOT, onerror=lambda e: sys.exit(1)):
        for name in list(dirs) + files:
            path = Path(base) / name
            if path == ROOT / ".git":
                if name in dirs:
                    dirs.remove(name)
                continue
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            if stat.S_ISLNK(mode):
                data, kind = os.fsencode(os.readlink(path)), "120000"
            elif stat.S_ISREG(mode):
                data = path.read_bytes()
                kind = "100755" if mode & 0o100 else "100644"
            else:
                raise ValueError("Not a task file")
            entries[str(path.relative_to(ROOT))] = [
                kind,
                base64.b64encode(data).decode(),
            ]
    print(json.dumps(entries))


if __name__ == "__main__":
    if sys.argv[1] == "setup":
        setup(json.load(sys.stdin))
    else:
        collect()
