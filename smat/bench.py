"""Task-local immutable Git trees. SQL owns mutable draft pointers, never a runner."""

import base64
import hashlib
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from . import tooling
from .acquisition import Acquisition, Tooling
from .board import Arguments, Identifier, error
from .db import transaction
from .git import GIT_ENV, components, git

MAX_FILES = 10000
MAX_BYTES = 16 * 1024 * 1024
Space = Literal["shared", "mine", "integration"]


class View(Arguments):
    """Inspect a live draft (default space per run) or integration. Omit path for recursive paths, give path for text, search for literal matches, diff=true for changes from base. Page with offset. Returns version for writes."""

    space: Space | None = None
    path: str | None = Field(None, min_length=1, max_length=256)
    search: str | None = Field(None, min_length=1, max_length=256)
    diff: bool = False
    offset: int = Field(0, ge=0, le=MAX_BYTES)
    job: Identifier | None = None


class Edit(Arguments):
    path: str = Field(min_length=1, max_length=256)
    text: str | None = Field(None, max_length=32768)
    replace: str | None = Field(None, min_length=1, max_length=32768)
    rename: str | None = Field(None, min_length=1, max_length=256)
    delete: bool = False

    @model_validator(mode="after")
    def check(self):
        if (self.text is not None) + (self.rename is not None) + self.delete != 1 or (
            self.replace and self.text is None
        ):
            raise ValueError("Choose one edit")
        return self


class Amend(Arguments):
    """Atomically change a draft at version. Supply edits (text writes file or replaces one exact replace substring; rename to new path; delete), or import a captured job, or reset explicitly to integration. Inspect diff before replacing work."""

    space: Literal["shared", "mine"] | None = None
    version: Identifier
    edits: list[Edit] = Field(default_factory=list, max_length=32)
    job: Identifier | None = None
    reset_to_integration: bool = False

    @model_validator(mode="after")
    def check(self):
        if bool(self.edits) + bool(self.job) + self.reset_to_integration != 1:
            raise ValueError("Choose exactly one change")
        return self


class Save(Arguments):
    """Commit a draft at version onto your peer branch, then use integrate. Requires your branch to be an ancestor of the draft base. Does not publish."""

    version: Identifier
    space: Literal["shared", "mine"] | None = None
    message: str = Field(min_length=1, max_length=256)


class Execute(Arguments):
    """Start a shell job (offline unless explicitly granted an experimental external bridge) on a disposable copy, returning a job ID. Check with job. Optional capture saves resulting files for view/amend, never .git. Changes otherwise vanish. Use integration to verify final tree. If reuse granted, environment selects an installed job ID (/tmp/smat-tools/bin prepended to PATH; inspect the environment for other search paths)."""

    space: Space | None = None
    version: Identifier | None = None
    command: str = Field(min_length=1, max_length=8192)
    cwd: str = Field(".", min_length=1, max_length=256)
    seconds: int = Field(60, ge=1, le=300)
    capture: bool = False
    environment: Identifier | None = None


class Job(Arguments):
    """Read a job including output and tested tree by ID or list recent team jobs. Owner may cancel a running job."""

    job: Identifier | None = None
    cancel: bool = False


JOB_TOOLS = {
    "execute": Execute,
    "acquire": tooling.Acquire,
    "inspect_metadata": tooling.InspectMetadata,
    "install": tooling.Install,
}
CONTRACTS = {
    "view": View,
    "amend": Amend,
    "save": Save,
    **JOB_TOOLS,
    "job": Job,
    "inventory": tooling.Inventory,
}


def check_profile(network, bridge, runner, grants):
    if network == "bridge":
        if not runner or not re.fullmatch("[0-9a-f]{64}", bridge or "") or grants != Tooling():
            raise ValueError("Experimental bridge requires a pinned runner and no tooling grants")
    elif bridge is not None or network not in ("offline", "public"):
        raise ValueError("Invalid command network profile")


def policy(cur, run):
    cur.execute(
        """SELECT w.*,a.filters,t.grants_json,b.bridge FROM workbenches w
        LEFT JOIN trial_bridges b USING(run_id)
        LEFT JOIN run_acquisition a USING(run_id)
        LEFT JOIN run_tooling t USING(run_id) WHERE w.run_id=%s""",
        (run,),
    )
    row = cur.fetchone()
    if row:
        if not row.get("grants_json"):
            raise ValueError("Missing tooling grants")
        if not row.get("filters"):
            raise ValueError("Missing acquisition policy")
        grants = Tooling.model_validate_json(row.pop("grants_json"))
        filters = Acquisition.model_validate_json(row.pop("filters"))
        grants.check(bool(row["runner"]), filters)
        check_profile(row["network"], row["bridge"], row["runner"], grants)
        row["tooling"] = grants.model_dump()
        row["acquisition"] = filters.model_dump(mode="json")
    return row


def lookup_enabled(config):
    return (
        config["network"] == "public"
        and config["acquisition"]["documents"]["policy"] != "offline"
    )


def tools(config, access, kind):
    if not config:
        return set()
    names = {"view"}
    if access == "edit":
        names.add("amend")
        if kind in ("git", "github"):
            names.add("save")
    if config["runner"]:
        names.update(("execute", "job"))
    grants = config["tooling"]
    if grants["acquire"]:
        names.update(("acquire", "job"))
        if config["runner"]:
            names.add("inspect_metadata")
    if grants["install"]:
        names.add("install")
    if any(grants.values()):
        names.add("inventory")
    if lookup_enabled(config):
        names.add("lookup")
    return names


def initialize(task):
    if task.kind in ("git", "github"):
        return tree(task, task.revision)
    git(task.root, "init", "--bare", task.repo)
    files = {}
    if task.kind == "directory":
        size = 0

        def fail(exc):
            raise exc

        for base, dirs, names, fd in os.fwalk(task.work, onerror=fail):
            for name in [*dirs, *names]:
                path = str((Path(base) / name).relative_to(task.work))
                components(path)
                info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if info.st_dev != task.work.stat().st_dev:
                    raise ValueError("Nested mount")
                if stat.S_ISDIR(info.st_mode):
                    continue
                size += info.st_size
                if (
                    not stat.S_ISREG(info.st_mode)
                    or size > MAX_BYTES
                    or len(files) >= MAX_FILES
                ):
                    raise ValueError("Expected a small ordinary input directory")
                with os.fdopen(
                    os.open(
                        name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd
                    ),
                    "rb",
                ) as f:
                    if os.fstat(f.fileno())[:3] != info[:3]:
                        raise ValueError("Input changed during import")
                    files[path] = [
                        "100755" if info.st_mode & 0o100 else "100644",
                        encode(f.read(info.st_size + 1)),
                    ]
    return import_files(task, files)


def tree(task, head):
    return git(task.repo, "rev-parse", head + "^{tree}")


def encode(data):
    return base64.b64encode(data).decode()


def checked(path):
    if not isinstance(path, str) or len(path) > 256:
        raise ValueError("Invalid path")
    components(path)
    return path


def mapping(task, oid):
    rows = git(task.repo, "ls-tree", "-r", "-z", "-l", oid).split("\0")[:-1]
    if len(rows) > MAX_FILES:
        raise ValueError("File count limit")
    result = {}
    size = 0
    for row in rows:
        meta, path = row.split("\t", 1)
        mode, kind, blob, n = meta.split()
        if kind != "blob":
            raise ValueError("Submodules not supported")
        size += int(n)
        if size > MAX_BYTES:
            raise ValueError("Snapshot limit")
        result[checked(path)] = (mode, blob)
    return result


def raw(task, *args, data=None):
    return subprocess.check_output(
        ["git", "-C", task.repo, *args], env=GIT_ENV, input=data, timeout=15
    )


def export_files(task, oid):
    items = mapping(task, oid)
    blobs = raw(
        task,
        "cat-file",
        "--batch",
        data=b"".join(b.encode() + b"\n" for _, b in items.values()),
    )
    result = {}
    i = 0
    for path, (mode, _) in items.items():
        j = blobs.index(b"\n", i)
        n = int(blobs[i:j].split()[-1])
        result[path] = [mode, encode(blobs[j + 1 : j + 1 + n])]
        i = j + n + 2
    return result


def write_tree(task, items):
    if len(items) > MAX_FILES:
        raise ValueError("File count limit")
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index"
        records = []
        for name, (mode, oid) in sorted(items.items()):
            parts = components(checked(name))
            if any("/".join(parts[:i]) in items for i in range(1, len(parts))):
                raise ValueError("File overlaps directory")
            records.append(f"{mode} {oid}\t{name}\0")
        git(task.repo, "read-tree", "--empty", index=index)
        git(
            task.repo,
            "update-index",
            "-z",
            "--index-info",
            index=index,
            stdin="".join(records).encode(),
        )
        return git(task.repo, "write-tree", index=index)


def import_files(task, files, original=None):
    if not isinstance(files, dict) or len(files) > MAX_FILES:
        raise ValueError("Invalid file set")
    items = {}
    size = 0
    for name, pair in files.items():
        checked(name)
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or pair[0] not in ("100644", "100755", "120000")
            or not isinstance(pair[1], str)
        ):
            raise ValueError("Invalid file")
        mode, body = pair
        data = base64.b64decode(body, validate=True)
        size += len(data)
        if size > MAX_BYTES:
            raise ValueError("Snapshot limit")
        if mode == "120000" and (not original or original.get(name) != pair):
            raise ValueError("No new symlinks")
        items[name] = (mode, git(task.repo, "hash-object", "-w", "--stdin", stdin=data))
    return write_tree(task, items)


def edit_tree(task, oid, edits):
    items = mapping(task, oid)
    for change in edits:
        path = checked(change.path)
        old = items.get(path)
        if old and old[0] == "120000":
            raise ValueError("Cannot edit symlink")
        if change.text is not None:
            text = change.text
            if change.replace:
                if not old:
                    raise ValueError("Missing target")
                source = git(task.repo, "cat-file", "blob", old[1], raw=True)
                if source.count(change.replace) != 1:
                    raise ValueError("Patch must match once")
                text = source.replace(change.replace, text)
            items[path] = (
                old[0] if old else "100644",
                git(task.repo, "hash-object", "-w", "--stdin", stdin=text.encode()),
            )
        elif not old or change.rename in items:
            raise ValueError("Missing target or rename collision")
        else:
            del items[path]
            if change.rename:
                items[checked(change.rename)] = old
    new = write_tree(task, items)
    mapping(task, new)
    return new


def state(head, base, oid=None):
    return {"head": head, "base_tree": base, "tree_id": oid or base}


def version(row):
    return hashlib.sha256((row["head"] + ":" + row["tree_id"]).encode()).hexdigest()[
        :32
    ]


def describe(row):
    return {**row, "version": version(row), "dirty": row["tree_id"] != row["base_tree"]}


def put(cur, run, space, draft):
    cur.execute(
        "REPLACE INTO drafts(run_id,space,head,base_tree,tree_id) VALUES (%s,%s,%s,%s,%s)",
        (run, space, draft["head"], draft["base_tree"], draft["tree_id"]),
    )


def get(cur, run, space):
    cur.execute(
        "SELECT head,base_tree,tree_id FROM drafts WHERE run_id=%s AND space=%s",
        (run, space),
    )
    return cur.fetchone()


def view(task, row, req):
    oid = row["tree_id"]
    result = describe(row)
    if req.diff:
        text = git(
            task.repo,
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            row["base_tree"],
            oid,
            "--",
            *([checked(req.path)] if req.path else []),
            raw=True,
        )
    elif req.search:
        proc = subprocess.run(
            [
                "git",
                "-C",
                task.repo,
                "grep",
                "-n",
                "-I",
                "-F",
                "-e",
                req.search,
                oid,
                "--",
                *([checked(req.path)] if req.path else []),
            ],
            check=False,
            capture_output=True,
            env=GIT_ENV,
            timeout=5,
        )
        if proc.returncode not in (0, 1):
            raise ValueError("Search failed")
        text = proc.stdout.decode(errors="replace").replace(oid + ":", "")
    elif req.path:
        text = git(
            task.repo, "cat-file", "blob", oid + ":" + checked(req.path), raw=True
        )
    else:
        text = git(task.repo, "ls-tree", "-r", "--name-only", oid)
    end = req.offset + 8192
    return {
        "result": dict(
            result,
            text=text[req.offset : end],
            next_offset=end if len(text) > end else None,
        )
    }


def conflict(row):
    result = error(
        "VERSION_CONFLICT", "Draft changed; view the current diff before retrying"
    )
    result["error"].update(describe(row))
    return result


def prepare(task, run, member, req, tip, integrated):
    from . import jobs

    if isinstance(req, Job):
        return {}
    if isinstance(req, tooling.Inventory):
        return tooling.prepare(task, run, req)
    if isinstance(req, (tooling.Acquire, tooling.InputCommand)):
        return {
            "result": {"job": os.urandom(16).hex()},
            "_tool": tooling.prepare(task, run, req),
        }
    space = req.space or task.layout
    if space == "mine":
        space = member
    with transaction() as cur:
        config = policy(cur, run)
        row = get(cur, run, space)
        captured = (
            jobs.captured(cur, run, req.job) if getattr(req, "job", None) else None
        )
    final = state(integrated, config["integrated_tree"])
    if not row:
        row = (
            final
            if space in ("integration", "shared") or task.kind not in ("git", "github")
            else state(tip, tree(task, tip))
        )
    if isinstance(req, View):
        if captured:
            row = state(captured["head"], captured["tree_id"], captured["output_tree"])
        return view(task, row, req)
    if req.version and req.version != version(row):
        return conflict(row)
    if isinstance(req, Execute):
        if req.cwd != ".":
            checked(req.cwd)
        if req.capture and task.access != "edit":
            return error("DENIED", "Review jobs are disposable only")
        reply = {"result": {"job": os.urandom(16).hex(), "space": space, **describe(row)}}
        if req.environment:
            reply["_tool"] = tooling.prepare(task, run, req)
        return reply
    if isinstance(req, Save):
        if row["tree_id"] == row["base_tree"]:
            return error("NO_CHANGES", "Draft is clean")
        if task.kind == "git" and git(
            task.member(member), "status", "--porcelain", "--ignored"
        ):
            return error("DIRTY", "Outstanding worktree changes")
        if git(task.repo, "merge-base", tip, row["head"]) != tip:
            return error(
                "DIVERGED",
                "Integrate your peer branch first or have another peer save this draft",
            )
        head = git(
            task.repo,
            "commit-tree",
            row["tree_id"],
            "-p",
            row["head"],
            stdin=req.message.encode(),
        )
        row = state(head, row["tree_id"])
    elif req.reset_to_integration:
        row = final
    elif captured:
        if captured["tree_id"] != row["tree_id"]:
            return conflict(row)
        row["tree_id"] = captured["output_tree"]
    else:
        row["tree_id"] = edit_tree(task, row["tree_id"], req.edits)
    return {"result": {"space": space, **describe(row)}}


def attach(cur, run, task):
    cur.execute(
        "INSERT INTO workbenches(run_id,layout,runner,network,integrated_tree) VALUES (%s,%s,%s,%s,%s)",
        (run, task.layout, task.runner, task.network, task.initial_tree),
    )
    cur.execute(
        "INSERT INTO run_acquisition(run_id,filters) VALUES (%s,%s)",
        (run, task.acquisition.model_dump_json()),
    )
    cur.execute(
        "INSERT INTO run_tooling(run_id,grants_json) VALUES (%s,%s)",
        (run, task.tooling.model_dump_json()),
    )
    if task.bridge:
        cur.execute("INSERT INTO trial_bridges(run_id,bridge) VALUES (%s,%s)", (run, task.bridge))
    prior = get(cur, task.previous, "shared") if task.previous else None
    put(cur, run, "shared", prior or state(task.revision, task.initial_tree))


def export(cur, run, config):
    from . import jobs

    cur.execute(
        "SELECT space,head,base_tree,tree_id FROM drafts WHERE run_id=%s ORDER BY space",
        (run,),
    )
    spaces = {r["space"]: describe(r) for r in cur.fetchall()}
    commands = jobs.list_jobs(cur, run)
    for job in commands:
        job["matches_integration"] = job["tree_id"] == config["integrated_tree"]
        job["matches_shared"] = job["tree_id"] == spaces["shared"]["tree_id"]
    filters = Acquisition.model_validate(config["acquisition"])
    return dict(
        config, destinations=filters.destinations(), spaces=spaces, jobs=commands
    )


def apply(cur, run, member, req, reply):
    from . import jobs

    if isinstance(req, (Execute, Job, tooling.Acquire, tooling.InputCommand)):
        return jobs.apply(cur, run, member, req, reply)
    if isinstance(req, (Save, Amend)):
        row = reply["result"]
        put(cur, run, row["space"], row)
        if isinstance(req, Save):
            cur.execute(
                """INSERT INTO task_branches(run_id,member_id,tip) VALUES (%s,%s,%s)
                          ON DUPLICATE KEY UPDATE tip=%s""",
                (run, member, row["head"], row["head"]),
            )
            if row["space"] == "shared":
                own = get(cur, run, member)
                if own and own["base_tree"] == own["tree_id"]:
                    put(cur, run, member, row)
    return reply


def advance(cur, run, member, head, oid, *, integration=False, includes_shared=False):
    space = "shared" if integration else member
    prior = get(cur, run, space)
    if prior and prior["base_tree"] != prior["tree_id"]:
        if not integration:
            return error("DIRTY", "Save or reconcile your private draft first")
    elif prior and (not integration or includes_shared):
        put(cur, run, space, state(head, oid))
    if integration:
        cur.execute(
            "UPDATE workbenches SET integrated_tree=%s WHERE run_id=%s", (oid, run)
        )
    return None
