"""Task-scoped tooling. SQL receipts, not content hashes, confer selection."""

import base64
import json
import re
import time
from contextlib import ExitStack, contextmanager
from typing import Annotated

from pydantic import Field, model_validator

from . import sources
from .acquisition import TOOLING
from .board import Arguments, Identifier, error
from .db import transaction
from .runner.host import (
    INPUTS,
    INSPECTION,
    INSPECTION_FILES,
    INSTALL_FILES,
    MAX_ENCODED,
    chunks,
)
from .runner.objects import ObjectError, Store

MIB = 1024 * 1024
QUOTA = 4096 * MIB
RUN_BYTES = 2048 * MIB
METADATA = 4 * MIB
Filename = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.+-]{0,199}$")]


class Acquire(Arguments):
    """Queue a public HTTPS distribution pinned by sha256 (hex) or integrity (one sha512-BASE64), or metadata=true for untrusted registry JSON (no hash needed; filter with inspect_metadata if available, or page with inventory). Pinned distributions only: up to 3 screened redirects. No queries, credentials or private information. Check job; use its ID, not the digest, to install. Set max_bytes to cover the expected size plus redirect bodies (default 16 MiB, up to 512 MiB; JSON capped at 4 MiB). This reserves that much of 2 GiB/run even on failure or cache hit."""

    url: str = Field(min_length=1, max_length=512)
    sha256: str | None = Field(None, pattern=r"^[0-9a-f]{64}$")
    integrity: str | None = Field(None, pattern=r"^sha512-[A-Za-z0-9+/]{86}==$")
    metadata: bool = False
    max_bytes: int = Field(16 * MIB, ge=1, le=INPUTS)

    @model_validator(mode="after")
    def check(self):
        if self.integrity:
            if self.sha256 or base64.b64encode(self.sha512).decode() != self.integrity[7:]:
                raise ValueError("Supply a single canonical pin")
        elif not self.metadata and not self.sha256:
            raise ValueError("Pin distribution bytes")
        return self

    @property
    def sha512(self):
        return base64.b64decode(self.integrity[7:], validate=True) if self.integrity else None

    @property
    def seconds(self):
        # The receipt describes the transfer deadline, not time waiting for the store.
        return sources.TEXT_SECONDS if self.metadata else sources.BINARY_SECONDS

    @property
    def reservation(self):
        return min(self.max_bytes, METADATA) if self.metadata else self.max_bytes


class InputCommand(Arguments):
    """An offline command with only explicitly selected inputs, no workspace."""

    command: str = Field(min_length=1, max_length=8192)
    seconds: int = Field(60, ge=1, le=300)


class Install(InputCommand):
    """Queue a non-root offline installation without a checkout. Map up to 128 filenames to successful acquisition job IDs under /tmp/inputs (512 MiB combined). Run command there to populate /tmp/smat-tools (1 GiB, 65536 ordinary files, no links). Check job for environment ID."""

    files: dict[Filename, Identifier] = Field(min_length=1, max_length=INSTALL_FILES)


class InspectMetadata(InputCommand):
    """Filter registry JSON offline without a checkout. Map up to 32 filenames to this run's metadata acquisition job IDs (32 MiB combined). Command runs in /tmp/inputs; parse JSON as data, never execute it. No files retained. Read job for exit_code, truncated and untrusted output (4096 bytes max)."""

    files: dict[Filename, Identifier] = Field(min_length=1, max_length=INSPECTION_FILES)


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
    return Store(root, task.id, object_limit=MAX_ENCODED, task_limit=QUOTA)


def reconcile(task, *, purge_run=None):
    """Keep only committed, unexpired task objects. Never follow peer paths.

    The object lock covers publication through receipt commit. Expire receipts
    first: a crash during unlink leaves only unselectable orphans. A concurrent
    continuation either wins the parent lock or binds after this sweep.
    """
    if purge_run is None and not (task.root / "tooling").exists():
        return
    objects = store(task)
    with objects.locked():
        with transaction() as cur:
            if purge_run is not None:
                cur.execute(
                    """SELECT r.state FROM runs r JOIN task_runs t USING(run_id)
                    WHERE t.run_id=%s AND t.task_id=%s FOR UPDATE""",
                    (purge_run, task.id),
                )
                row = cur.fetchone()
                cur.execute(
                    "SELECT 1 FROM task_runs WHERE previous_run=%s FOR UPDATE", (purge_run,)
                )
                if not row or row["state"] != "stopped" or cur.fetchone():
                    raise ValueError("Purge only from the latest stopped task run")
                cur.execute(
                    """UPDATE command_jobs j JOIN task_runs t USING(run_id)
                    JOIN tool_requests r USING(run_id,job_id)
                    SET j.result=JSON_SET(j.result,'$.released',CAST('true' AS JSON))
                    WHERE t.task_id=%s AND j.state='finished'
                    AND r.operation IN ('install','acquire') AND j.result->'$.sha256' IS NOT NULL""",
                    (task.id,),
                )
            cur.execute(
                """SELECT DISTINCT j.result->>'$.sha256' AS digest
                FROM command_jobs j JOIN task_runs t USING(run_id)
                JOIN tool_requests r USING(run_id,job_id)
                WHERE t.task_id=%s AND j.state='finished' AND r.operation IN ('install','acquire')
                AND j.result->'$.released' IS NULL AND j.result->'$.sha256' IS NOT NULL""",
                (task.id,),
            )
            keep = {r["digest"] for r in cur.fetchall()}
        count = size = 0
        for path in objects.path.iterdir():
            if not re.fullmatch(r"[0-9a-f]{64}", path.name):
                raise ObjectError("Unexpected task store entry")
            if path.name not in keep:
                size += path.lstat().st_size
                path.unlink()
                count += 1
        return {"task_id": task.id, "removed_objects": count, "removed_bytes": size}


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
        AND j.result->'$.released' IS NULL AND JSON_EXTRACT(j.result,'$.sha256') IS NOT NULL""" + where,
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
    if isinstance(req, InputCommand):
        limit = INSPECTION if metadata else INPUTS
        if sum(items[k]["size"] for k in keys) > limit:
            return error("LIMIT", f"At most {limit // MIB} MiB combined tooling inputs")
    params["digests"] = {k: item["sha256"] for k, item in items.items()}
    return {"operation": operation, "parameters": params, "reserved": 0}


@contextmanager
def inputs(task, job):
    """Verify all selected files before sending anything to the offline runner."""
    if not job["operation"]:
        yield {}, 0, ()
        return
    params = json.loads(job["parameters"])
    objects = store(task)
    restore = job["operation"] == "execute"
    names = {"": params["environment"]} if restore else params["files"]
    with ExitStack() as stack:
        streams = []
        files = []
        for name, key in names.items():
            try:
                source, size = stack.enter_context(objects.verified(params["digests"][key]))
            except FileNotFoundError:
                raise ObjectError("Stored object missing; no automatic download") from None
            streams.append(chunks(source, size))
            files.append([name, size])
        args = {"restore": True} if restore else {job["operation"]: files}
        yield args, sum(n for _, n in files), (part for stream in streams for part in stream)


def download(task, run, job, objects, active):
    """Called under the task object lock, outside any SQL transaction."""
    req = Acquire.model_validate_json(job["parameters"])
    host = sources.destination(req.url, task.acquisition.tooling, TOOLING)
    # Only reuse a verified response to this exact request in this run. An
    # arbitrary hash (even one in the store) is not evidence of its origin.
    if req.sha256 or req.integrity:
        with transaction() as cur:
            cur.execute(
                """SELECT j.job_id,j.result FROM command_jobs j JOIN tool_requests r USING(run_id,job_id)
                WHERE j.run_id=%s AND j.state='finished' AND r.operation='acquire'
                AND r.parameters=CAST(%s AS JSON) AND j.result->'$.released' IS NULL AND JSON_EXTRACT(j.result,'$.sha256') IS NOT NULL
                ORDER BY j.seq DESC LIMIT 1""",
                (run, job["parameters"]),
            )
            prior = cur.fetchone()
        if prior:
            try:
                receipt = json.loads(prior["result"])
                digest = req.sha256 or receipt["sha256"]
                with objects.verified(digest, sha512=req.sha512) as (_, size):
                    return dict(receipt, cached_from=prior["job_id"], size=size, stored=False)
            except FileNotFoundError:
                raise ObjectError("Stored object missing; no automatic download") from None
    if not active():
        raise TimeoutError
    if req.reservation > objects.remaining():
        raise ObjectError("Insufficient task storage for requested byte limit")
    redirects = []
    if req.metadata:
        data = sources._get(req.url, host, req.reservation, (b"application/json",), active=active)
        if not data or len(data) > req.reservation:
            raise ObjectError("Empty or oversized transfer")
        try:
            json.loads(data.decode())
        except (RecursionError, ValueError):
            raise ObjectError("Invalid or deeply nested registry JSON") from None
        stream = (data,)
    else:
        stream = sources._chunks(
            req.url, host, req.reservation, sources.DISTRIBUTIONS, active=active,
            origins=task.acquisition.tooling, redirects=redirects,
        )
    receipt = objects.ingest_locked(stream, req.sha256, sha512=req.sha512)
    if redirects:
        receipt["redirects"] = redirects
    return dict(receipt, fetched_at=int(time.time()))
