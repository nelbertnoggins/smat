"""Small, task-scoped tooling. SQL receipts, not content hashes, confer selection."""

import hashlib
import json
import time
from typing import Annotated

from pydantic import Field, model_validator

from . import sources
from .acquisition import TOOLING
from .board import Arguments, Identifier, error
from .db import transaction
from .runner.host import ATTACHMENT, INPUTS
from .runner.objects import ObjectError, Store

MIB = 1024 * 1024
OBJECT = INPUTS
QUOTA = 32 * MIB
RUN_BYTES = 64 * MIB
METADATA = 512 * 1024
Filename = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.+-]{0,199}$")]


class Acquire(Arguments):
    """Queue a public HTTPS distribution pinned by sha256, or metadata=true for untrusted registry JSON (no hash needed; filter with inspect_metadata if available, or page with inventory). No queries, credentials, redirects or private information. Check job; use its ID, not the digest, to install. Set max_bytes to the expected size if known; each request reserves this much run budget even on failure."""

    url: str = Field(min_length=1, max_length=512)
    sha256: str | None = Field(None, pattern=r"^[0-9a-f]{64}$")
    metadata: bool = False
    max_bytes: int = Field(OBJECT, ge=1, le=OBJECT)

    @model_validator(mode="after")
    def check(self):
        if not self.metadata and not self.sha256:
            raise ValueError("Pin distribution bytes")
        return self

    @property
    def reservation(self):
        return min(self.max_bytes, METADATA) if self.metadata else self.max_bytes


class InputCommand(Arguments):
    """An offline command with only explicitly selected inputs, no workspace."""

    files: dict[Filename, Identifier] = Field(min_length=1, max_length=32)
    command: str = Field(min_length=1, max_length=8192)
    seconds: int = Field(60, ge=1, le=300)


class Install(InputCommand):
    """Queue a non-root offline installation without a checkout. Map filenames to successful acquisition job IDs under /tmp/inputs (9 MiB combined). Run command there to populate /tmp/smat-tools (16 MiB, 2048 ordinary files, no links). E.g. python -m pip install --no-index --find-links=. --only-binary=:all: --no-compile --target /tmp/smat-tools NAME. Check job for environment ID."""


class InspectMetadata(InputCommand):
    """Filter registry JSON offline without a checkout. Map filenames to this run's metadata acquisition job IDs (9 MiB combined). Command runs in /tmp/inputs; use e.g. python -I to parse JSON as data, never execute it. No files retained. Read job for exit_code, truncated and untrusted output (4096 bytes max)."""


class Inventory(Arguments):
    """List successful task tooling receipts permitted for selection, newest first. Supply metadata=acquisition job ID to read untrusted registry JSON from this run. Page either with offset. Stored bytes are checked again on use."""

    metadata: Identifier | None = None
    offset: int = Field(0, ge=0, le=METADATA)


def store(task):
    # Co-locate with the task for removal, never with its repository or reports.
    root = task.root / "tooling"
    root.mkdir(mode=0o700, exist_ok=True)
    if root.is_symlink():
        raise ObjectError("Invalid task tooling directory")
    return Store(root, task.id, object_limit=ATTACHMENT, task_limit=QUOTA)


def read_object(objects, digest):
    try:
        return objects.read(digest)
    except FileNotFoundError:
        raise ObjectError("Stored object missing; no automatic download") from None


def receipts(cur, task, run, *, keys=None, offset=0):
    """A failed, interrupted or foreign job can never supply an object."""
    # Filter before pagination. Hidden metadata and incompatible installations
    # must not displace an older, usable environment in a reuse-only run.
    grants = task.tooling
    args = [task.id]
    choices = []
    if grants.reuse:
        choices.append("(r.operation='install' AND w.runner=%s)")
        args.append(task.runner)
    if grants.acquire:
        choices.append("(r.operation='acquire' AND j.run_id=%s)")
        args.append(run)
    if grants.install and grants.reuse:
        choices.append("(r.operation='acquire' AND r.parameters->'$.metadata'=false)")
    if not choices:
        return {}
    where = " AND (" + " OR ".join(choices) + ")"
    if keys:
        where += " AND j.job_id IN (" + ",".join(["%s"] * len(keys)) + ")"
        args.extend(keys)
    else:
        where += " ORDER BY j.seq DESC LIMIT 17 OFFSET %s"
        args.append(offset)
    cur.execute(
        """SELECT j.run_id,j.job_id,j.owner_id,j.result,r.operation,r.parameters,w.runner
        FROM command_jobs j JOIN task_runs t USING(run_id)
        JOIN tool_requests r USING(run_id,job_id) JOIN workbenches w USING(run_id)
        WHERE t.task_id=%s AND j.state='finished'
        AND JSON_EXTRACT(j.result,'$.sha256') IS NOT NULL""" + where,
        args,
    )
    items = {}
    for row in cur.fetchall():
        result = json.loads(row.pop("result"))
        params = json.loads(row.pop("parameters"))
        if row["operation"] == "acquire":
            row["fetched_at"] = result["fetched_at"]
        else:
            row["platform"] = result["platform"]
        row.update(params)
        row.update(sha256=result["sha256"], size=result["size"])
        items[row["job_id"]] = row
    return items


def prepare(task, run, req):
    if isinstance(req, Acquire):
        sources.destination(req.url, task.acquisition.tooling, TOOLING)
        return {
            "operation": "acquire",
            "parameters": req.model_dump(),
            "reserved": req.reservation,
        }
    if isinstance(req, Inventory):
        with transaction() as cur:
            if not req.metadata:
                rows = list(receipts(cur, task, run, offset=req.offset).values())
                return {"result": {
                    "receipts": rows[:16],
                    "next_offset": req.offset + 16 if len(rows) > 16 else None,
                }}
            item = receipts(cur, task, run, keys=[req.metadata]).get(req.metadata)
        if not item or not item.get("metadata"):
            return error("NOT_FOUND", "No permitted metadata receipt")
        text = store(task).read(item["sha256"]).decode()
        end = req.offset + 8192
        return {"result": {
            "untrusted_text": text[req.offset:end],
            "next_offset": end if end < len(text) else None,
        }}
    metadata = isinstance(req, InspectMetadata)
    if isinstance(req, InputCommand):
        operation = "inspect_metadata" if metadata else "install"
        required = "acquire"
        keys = list(req.files.values())
        params = {"files": req.files}
        if not metadata:
            params["prefix"] = "/tmp/smat-tools"
    else:
        if not task.tooling.reuse:
            return error("DENIED", "Environment reuse not granted")
        operation, required = "execute", "install"
        keys = [req.environment]
        params = {"environment": req.environment}
    with transaction() as cur:
        items = receipts(cur, task, run, keys=keys)
    for key in keys:
        item = items.get(key)
        if (
            not item
            or item["operation"] != required
            or item.get("metadata", False) != metadata
        ):
            return error("NOT_FOUND", "No compatible task tooling receipt")
    if sum(items[k]["size"] for k in keys) > (INPUTS if isinstance(req, InputCommand) else ATTACHMENT):
        return error("LIMIT", "At most 9 MiB combined tooling inputs")
    params["digests"] = {k: item["sha256"] for k, item in items.items()}
    return {"operation": operation, "parameters": params, "reserved": 0}


def inputs(task, job):
    params = json.loads(job["parameters"])
    objects = store(task)
    if job["operation"] == "execute":
        return {"restore": True}, read_object(objects, params["digests"][params["environment"]])
    parts, files = [], []
    for name, key in params["files"].items():
        part = read_object(objects, params["digests"][key])
        files.append([name, len(part)])
        parts.append(part)
    return {job["operation"]: files}, b"".join(parts)


def download(task, run, job, objects, active):
    """Called under the task object lock, outside any SQL transaction."""
    req = Acquire.model_validate_json(job["parameters"])
    host = sources.destination(req.url, task.acquisition.tooling, TOOLING)
    # Only reuse a verified response to this exact request in this run. An
    # arbitrary hash (even one in the store) is not evidence of its origin.
    if req.sha256:
        with transaction() as cur:
            cur.execute(
                """SELECT j.job_id,j.result FROM command_jobs j JOIN tool_requests r USING(run_id,job_id)
                WHERE j.run_id=%s AND j.state='finished' AND r.operation='acquire'
                AND r.parameters=CAST(%s AS JSON) AND JSON_EXTRACT(j.result,'$.sha256') IS NOT NULL
                ORDER BY j.seq DESC LIMIT 1""",
                (run, job["parameters"]),
            )
            prior = cur.fetchone()
        if prior:
            return {
                "cached_from": prior["job_id"],
                "fetched_at": json.loads(prior["result"])["fetched_at"],
            }, read_object(objects, req.sha256)
    if not active():
        raise TimeoutError
    types = (b"application/json",) if req.metadata else sources.DISTRIBUTIONS
    data = sources._get(req.url, host, req.reservation, types, active=active)
    if not data or len(data) > req.reservation:
        raise ObjectError("Empty or oversized transfer")
    if req.sha256 and hashlib.sha256(data).hexdigest() != req.sha256:
        raise ObjectError("SHA-256 mismatch; bytes discarded")
    if req.metadata:
        try:
            json.loads(data.decode())
        except (RecursionError, ValueError):
            raise ObjectError("Invalid or deeply nested registry JSON") from None
    return {"fetched_at": int(time.time())}, data
