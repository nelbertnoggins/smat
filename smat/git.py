import subprocess

OBJECT_ID = r"(?:[a-f0-9]{40}|[a-f0-9]{64})"

GIT_ENV = {
    "PATH": "/usr/bin:/bin",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_ALLOW_PROTOCOL": "file",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_LITERAL_PATHSPECS": "1",
    **{
        f"GIT_{role}_{key}": val
        for role in ("AUTHOR", "COMMITTER")
        for key, val in [("NAME", "SMAT"), ("EMAIL", "smat@localhost")]
    },
}


def git(
    root,
    *args,
    stdin=None,
    index=None,
    lock=None,
    conflict=False,
    raw=False,
    timestamp=None,
):
    env = GIT_ENV if index is None else GIT_ENV | {"GIT_INDEX_FILE": str(index)}
    if timestamp is not None:
        env = env | {
            "GIT_" + role + "_DATE": f"@{timestamp} +0000"
            for role in ("AUTHOR", "COMMITTER")
        }
    result = subprocess.run(
        ["git", "-C", root, "-c", "core.hooksPath=/dev/null", "-c", "gc.auto=0", *args],
        check=False,
        env=env,
        input=stdin,
        capture_output=True,
        timeout=30,
        pass_fds=() if lock is None else (lock,),
    )
    if args[0] == "merge-tree" and result.returncode in (0, 1):
        tree, *paths = result.stdout.decode().removesuffix("\0").split("\0")
        if bool(paths) != bool(result.returncode):
            raise ValueError("Unexpected merge result")
        return tree, paths
    if conflict and result.returncode == 2:
        return None
    if result.returncode:
        raise ValueError(f"Git {args[0]} failed; check the workspace and Git metadata")
    return result.stdout.decode() if raw else result.stdout.decode().rstrip("\n")


def components(path):
    parts = path.split("/") if path is not None else []
    if any(
        not p
        or p in (".", "..")
        or p.lower() == ".git"
        or "\\" in p
        or any(ord(c) < 32 for c in p)
        for p in parts
    ):
        raise ValueError("Unsafe path")
    return parts
