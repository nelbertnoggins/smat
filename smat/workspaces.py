"""Persistent process workspaces. SQL chooses tips; Git and report files project them."""

import fcntl
import hashlib
import json
import os
import stat
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from uuid import uuid4

from . import bench, sources, tasks
from .acquisition import Acquisition, Tooling
from .board import error
from .db import transaction
from .git import components, git


def identity(work, home):
    if (
        not work.is_dir()
        or not home.is_dir()
        or work.samefile(home)
        or work.resolve().is_relative_to(home.resolve())
        or home.resolve().is_relative_to(work.resolve())
    ):
        raise ValueError("Mount a separate task directory and SMAT home")
    parts = []
    for path in (work, home):
        s = path.stat()
        parts.append((s.st_dev, s.st_ino))
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def source(work, kind):
    if kind != "git":
        if os.path.lexists(work / ".git"):
            raise ValueError("Workspace is now a Git checkout")
        return kind
    meta = work / ".git"
    if not meta.is_dir() or meta.is_symlink():
        raise ValueError(
            "Mount a standalone checkout with its own .git directory, not a linked worktree"
        )
    return git(work, "rev-parse", "--verify", "HEAD^{commit}")


def read(root, path):
    # Open each component relative to a pinned parent; never traverse symlinks,
    # special files, other mounts or the source repository's private metadata.
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        device = os.fstat(fd).st_dev
        for part in components(path):
            child = os.open(
                part, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd
            )
            os.close(fd)
            fd = child
            if os.fstat(fd).st_dev != device:
                raise ValueError("Nested mount")
        info = os.fstat(fd)
        if stat.S_ISDIR(info.st_mode):
            entries = sorted(e for e in os.listdir(fd) if e.lower() != ".git")
            return {"entries": entries[:128], "truncated": len(entries) > 128}
        if not stat.S_ISREG(info.st_mode) or info.st_size > 32768:
            raise ValueError("Expected small text file")
        return {"text": os.read(fd, 32768).decode()}
    finally:
        os.close(fd)


def install(dest, content):
    """Publish complete bytes or leave the occupant untouched, including symlinks."""
    if not os.path.lexists(dest):
        with tempfile.NamedTemporaryFile(dir=dest.parent) as tmp:
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
            try:
                os.link(tmp.name, dest)
            except FileExistsError:
                pass
    if (
        not stat.S_ISREG(dest.lstat().st_mode)
        or dest.stat().st_size != len(content)
        or dest.read_bytes() != content
    ):
        raise ValueError(
            f"Output conflict: {dest.name}; move the existing file and retry"
        )


@dataclass(frozen=True)
class Task:
    work: Path
    home: Path
    id: str
    kind: str
    identity: str
    source: str
    revision: str
    output: bool
    previous: str | None = None

    access: str = "edit"
    snapshots: tuple = ()
    layout: str = "shared"
    runner: str | None = None
    network: str = "offline"
    initial_tree: str | None = None
    acquisition: Acquisition = Acquisition()
    tooling: Tooling = Tooling()
    bridge: str | None = None

    @property
    def config(self):
        if self.initial_tree:
            return {
                "layout": self.layout,
                "runner": self.runner,
                "network": self.network,
                "bridge": self.bridge,
                "acquisition": self.acquisition.model_dump(mode="json"),
                "tooling": self.tooling.model_dump(),
            }

    @property
    def tools(self):
        return tasks.allowed(self.kind, self.access, self.snapshots, self.config)

    @property
    def root(self):
        return self.home / "tasks" / self.id

    @property
    def repo(self):
        return self.root / "repository.git"

    def member(self, member):
        return self.root / "members" / member

    @classmethod
    def new(
        cls,
        work,
        home,
        kind="auto",
        output=False,
        *,
        access=None,
        web=(),
        remote=None,
        layout="shared",
        runner=None,
        network="offline",
        acquisition=Acquisition(),
        tooling=Tooling(),
        bridge=None,
    ):
        if kind == "auto":
            kind = "git" if os.path.lexists(work / ".git") else "directory"
        if kind not in ("directory", "output", "git") or (
            kind != "git" and os.path.lexists(work / ".git")
        ):
            raise ValueError("Use a separate ordinary directory for inputs or outputs")
        rev = source(work, kind)
        snapshots = tuple(web)
        if remote:
            if kind != "output":
                raise ValueError("Use an ordinary output mount for a GitHub task")
            client, snapshot = remote
            kind, rev = "github", snapshot["revision"]
            snapshots = (snapshot, *snapshots)
        task = cls(
            work,
            home,
            uuid4().hex,
            kind,
            identity(work, home),
            rev,
            rev,
            output,
            access=access or ("review" if remote else "edit"),
            snapshots=snapshots,
            layout=layout,
            runner=runner,
            network=network,
            acquisition=acquisition,
            tooling=tooling,
            bridge=bridge,
        )
        task.validate()
        task.root.mkdir(mode=0o700, parents=True)
        (task.root / "members").mkdir()
        (task.root / "reports").mkdir()
        if kind in ("git", "github"):
            # Fetch only HEAD into a clean bare clone, without user remotes,
            # index, credentials, config, hooks, alternates or hard links.
            git(
                task.root,
                "init",
                "--bare",
                "--object-format=" + ("sha256" if len(rev) == 64 else "sha1"),
                "-b",
                "integration",
                task.repo,
            )
            if remote:
                client.fetch(task.repo, snapshot)
            else:
                git(
                    task.repo,
                    "fetch",
                    "--depth=1",
                    "--no-tags",
                    work,
                    "HEAD:refs/heads/integration",
                )
            if git(task.repo, "rev-parse", "HEAD") != rev:
                raise ValueError("Source changed during import")
        task = replace(task, initial_tree=bench.initialize(task))
        # SQL stores tree IDs, including uncommitted/captured snapshots that
        # do not yet have branch refs. They must survive later fetches.
        git(task.repo, "config", "gc.auto", "0")
        git(task.repo, "config", "gc.pruneExpire", "never")
        (task.root / "identity").write_text(task.identity)
        return task

    @classmethod
    def reopen(
        cls,
        work,
        home,
        record,
        *,
        continuing=False,
        output=False,
        access=None,
        web=(),
        layout="shared",
        runner=None,
        network="offline",
        acquisition=Acquisition(),
        tooling=Tooling(),
        bridge=None,
    ):
        data = record.get("task")
        if not data:
            raise ValueError("No durable task for this run")
        with transaction() as cur:
            mode, snapshots = tasks.inputs(cur, record["run_id"])
            config = bench.policy(cur, record["run_id"])
        if config and not continuing:
            tooling = Tooling.model_validate(config["tooling"])
            acquisition = Acquisition.model_validate(config["acquisition"])
            bridge = config["bridge"]
            layout, runner, network = (
                config["layout"],
                config["runner"],
                config["network"],
            )
        if mode != data.get("access") or sources.summary(snapshots) != data.get(
            "sources"
        ):
            raise ValueError("Task permissions or sources changed")
        if continuing:
            # The pinned remote belongs to the task, not a grant to fetch again.
            mode = access or ("review" if data["kind"] == "github" else "edit")
            snapshots = (snapshots[:1] if data["kind"] == "github" else []) + list(web)
        task = cls(
            work,
            home,
            data["task_id"],
            data["kind"],
            data["identity_hash"],
            data["source_revision"],
            data["integrated"] if continuing else record["revision"],
            output if continuing else data["allow_output"],
            record["run_id"] if continuing else data["previous_run"],
            mode,
            tuple(snapshots),
            layout,
            runner,
            network,
            config["integrated_tree"] if config else None,
            acquisition,
            tooling,
            bridge,
        )
        task.validate()
        if (
            not (task.root / "identity").is_file()
            or (task.root / "identity").read_text() != task.identity
        ):
            raise ValueError("Missing or mismatched task home")
        if continuing and not config:
            if task.kind in ("git", "github"):
                task = replace(task, initial_tree=bench.tree(task, task.revision))
            else:
                raise ValueError("Start a new directory task with this image")
        if continuing and record["state"] != "stopped":
            raise ValueError("Only stopped tasks can be continued")
        return task

    def validate(self):
        self.tooling.check(bool(self.runner), self.acquisition)
        bench.check_profile(self.network, self.bridge, self.runner, self.tooling)
        if self.bridge and (self.kind == "github" or self.snapshots):
            raise ValueError("Experimental bridge requires local inputs only")
        if self.layout not in ("shared", "mine"):
            raise ValueError("Invalid workbench profile")
        revision = source(self.work, self.kind)
        if self.kind == "github":
            snapshot = self.snapshots[0]
            revision = snapshot["revision"]
            if snapshot["kind"] == "pull" and self.access != "review":
                raise ValueError("Pull requests are review-only")
        tasks.allowed(self.kind, self.access, self.snapshots, self.config)
        if identity(self.work, self.home) != self.identity or revision != self.source:
            raise ValueError("Workspace or source revision changed")
        if self.output and (
            self.kind == "git"
            or not os.access(self.work, os.W_OK)
            or os.statvfs(self.work).f_flag & os.ST_RDONLY
        ):
            raise ValueError("Output requires a writable non-Git mount")

    @contextmanager
    def locked(self):
        with (self.root / "workspace.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield lock.fileno()

    def checkout(self, member, *, restore=False):
        path = self.member(member)
        with self.locked() as lock:
            self.validate()
            if not path.exists() and not restore:
                if self.kind == "git":
                    git(
                        self.repo,
                        "worktree",
                        "add",
                        "-b",
                        "peer/" + member,
                        path,
                        self.revision,
                        lock=lock,
                    )
                else:
                    # Remote trees never become a Copilot working directory. Even
                    # project-local harness configuration must remain inert data.
                    if self.kind == "github":
                        git(
                            self.repo,
                            "branch",
                            "peer/" + member,
                            self.revision,
                            lock=lock,
                        )
                    path.mkdir(mode=0o700)
            self.check(member)

    def check(self, member):
        path = self.member(member)
        if not path.is_dir() or path.is_symlink():
            raise ValueError("Missing member workspace")
        if self.kind == "github":
            git(self.repo, "rev-parse", "--verify", "refs/heads/peer/" + member)
        if self.kind == "git" and (
            not (path / ".git").is_file()
            or git(path, "branch", "--show-current") != "peer/" + member
            or Path(
                git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
            )
            != self.repo
        ):
            raise ValueError("Mismatched worktree")

    def repair(self, run):
        with self.locked() as lock:
            self.project(run, lock)

    def project(self, run, lock):
        self.validate()
        # Repair only the latest run. A historical run must never undo a
        # continuation's branch or re-enable an old publication grant.
        with transaction() as cur:
            cur.execute(
                "SELECT * FROM task_runs WHERE task_id=%s ORDER BY seq DESC LIMIT 1",
                (self.id,),
            )
            t = cur.fetchone()
            if not t or t["run_id"] != run:
                raise ValueError("Not the latest task run")
            cur.execute(
                "SELECT member_id,tip FROM task_branches WHERE run_id=%s", (run,)
            )
            branches = cur.fetchall()
            cur.execute(
                "SELECT name,version,content FROM artifacts WHERE run_id=%s", (run,)
            )
            reports = cur.fetchall()
        if self.kind in ("git", "github"):
            tip = t["integrated"]
            old = git(self.repo, "rev-parse", "refs/heads/integration")
            if old != tip:
                git(self.repo, "merge-base", "--is-ancestor", old, tip)
                git(
                    self.repo,
                    "update-ref",
                    "refs/heads/integration",
                    tip,
                    old,
                    lock=lock,
                )
            for row in branches:
                member, new = row["member_id"], row["tip"]
                self.check(member)
                if self.kind == "github":
                    ref = "refs/heads/peer/" + member
                    old = git(self.repo, "rev-parse", ref)
                    if old != new:
                        git(self.repo, "merge-base", "--is-ancestor", old, new)
                        git(self.repo, "update-ref", ref, new, old, lock=lock)
                    continue
                path = self.member(member)
                old = git(path, "rev-parse", "HEAD")
                if old != new:
                    git(path, "merge-base", "--is-ancestor", old, new)
                    # Refuse to overwrite unsaved work. If interrupted between
                    # index refresh and ref update the index already matches new.
                    if git(path, "write-tree") != git(
                        path, "rev-parse", new + "^{tree}"
                    ):
                        git(path, "read-tree", "-u", "-m", old, new, lock=lock)
                    git(path, "update-ref", "HEAD", new, old, lock=lock)
        for row in reports:
            file = tasks.filename(self.id, row["name"], row["version"])
            content = row["content"].encode()
            install(self.root / "reports" / file, content)
            if t["allow_output"]:
                install(self.work / file, content)

    def prepare(self, member, req, tip, integrated):
        """Prepare immutable objects only. No refs move before SQL commits."""
        self.validate()
        if isinstance(req, tasks.Files):
            if self.kind == "output":
                return error("UNAVAILABLE", "Output-only task")
            if self.kind == "directory":
                return {"result": read(self.work, req.path)}
            head = integrated if req.integration else tip
            key = head + ":" + ("/".join(components(req.path)))
            kind = git(self.repo, "cat-file", "-t", key)
            if kind == "tree":
                entries = git(self.repo, "ls-tree", "--name-only", "-z", key).split(
                    "\0"
                )[:-1]
                return {
                    "result": {
                        "head": head,
                        "entries": entries[:128],
                        "truncated": len(entries) > 128,
                    }
                }
            if kind != "blob" or int(git(self.repo, "cat-file", "-s", key)) > 32768:
                raise ValueError("Not a small file")
            # cat-file never follows a symlink out of the Git tree.
            return {
                "result": {
                    "head": head,
                    "text": git(self.repo, "cat-file", "blob", key, raw=True),
                }
            }
        if isinstance(req, tasks.Publish):
            if self.output and os.path.lexists(
                self.work / tasks.filename(self.id, req.name, req.expected_version + 1)
            ):
                return error("OUTPUT_CONFLICT", "Output path already exists")
            return {"result": {}}
        if self.kind not in ("git", "github"):
            return error("UNAVAILABLE", "Requires a repository task")
        if self.access != "edit":
            return error("DENIED", "Review cannot change repository content")
        if isinstance(req, (tasks.Commit, tasks.BaseOn)):
            if isinstance(req, tasks.BaseOn):
                if tip != self.revision:
                    return error(
                        "VERSION_CONFLICT", "Only an untouched branch can choose a base"
                    )
            elif req.expected_head != tip:
                return error("VERSION_CONFLICT", "Read the current branch first")
            self.check(member)
            if self.kind == "git" and git(
                self.member(member), "status", "--porcelain", "--ignored"
            ):
                return error("DIRTY", "Member workspace has outstanding local changes")
            if isinstance(req, tasks.BaseOn):
                # SQL authorizes the selected tip before projection; don't read
                # an arbitrary object or move a ref on the peer's word alone.
                return {"result": {"commit": req.commit}}
            tree = self.write_files(tip, req.files)
            if tree == git(self.repo, "rev-parse", tip + "^{tree}"):
                return error("NO_CHANGES", "Nothing to commit")
            commit = git(
                self.repo, "commit-tree", tree, "-p", tip, stdin=req.message.encode()
            )
            return {"result": {"commit": commit}}
        if req.resolutions and not req.expected_integration:
            return error(
                "INVALID_REQUEST", "Pin expected_integration when resolving conflicts"
            )
        if req.expected_integration and req.expected_integration != integrated:
            return error("VERSION_CONFLICT", "Integration changed; compare again")
        if self.kind == "github" and req.commit == self.source:
            tip = self.source
        elif req.commit != tip or tip == self.revision:
            return error("VERSION_CONFLICT", "Supply your latest commit")
        if git(self.repo, "merge-base", integrated, tip) == tip:
            return {"result": {"integrated": integrated}}
        tree, paths = git(
            self.repo,
            "merge-tree",
            "--write-tree",
            "--name-only",
            "--no-messages",
            "-z",
            integrated,
            tip,
        )
        if paths and not req.resolutions:
            result = error(
                "MERGE_CONFLICT",
                "Both versions retained. Compare files with and without integration=true; retry with expected_integration and resolutions.",
            )
            result["error"].update(
                expected_integration=integrated, paths=paths[:8], total=len(paths)
            )
            return result
        if req.resolutions:
            if {change.path for change in req.resolutions} != set(paths):
                return error("INVALID_REQUEST", "Resolve exactly the conflicting paths")
            for path in paths:
                modes = {
                    git(self.repo, "ls-tree", "-z", head, "--", path)[:6]
                    for head in (tip, integrated, tree)
                }
                if modes not in ({"100644"}, {"100755"}):
                    return error(
                        "UNAVAILABLE",
                        "Only regular files of matching modes can be resolved",
                    )
            # Start from Git's merged tree, not either branch. Preserve all
            # clean changes and replace only the explicitly resolved files.
            tree = self.write_files(tree, req.resolutions)
        merged = git(
            self.repo,
            "commit-tree",
            tree,
            "-p",
            integrated,
            "-p",
            tip,
            stdin=f"chore: integrate peer {member}".encode(),
        )
        return {"result": {"integrated": merged}}

    def write_files(self, base, files):
        with tempfile.TemporaryDirectory() as tmp:
            index = Path(tmp) / "index"
            git(self.repo, "read-tree", base, index=index)
            if len({change.path for change in files}) != len(files):
                raise ValueError("Duplicate paths")
            for change in files:
                path = "/".join(components(change.path))
                current = git(self.repo, "ls-tree", "-z", base, "--", path)
                mode = current[:6] if current else "100644"
                if mode not in ("100644", "100755"):
                    raise ValueError("Not a regular file")
                oid = git(
                    self.repo,
                    "hash-object",
                    "-w",
                    "--stdin",
                    stdin=change.text.encode(),
                )
                git(
                    self.repo,
                    "update-index",
                    "--add",
                    "--cacheinfo",
                    mode,
                    oid,
                    path,
                    index=index,
                )
            return git(self.repo, "write-tree", index=index)
