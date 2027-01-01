"""Run-scoped command receipts. No local fallback when the broker is absent."""

import json
import re
import select
import socket
import subprocess
import threading
import time
from contextlib import contextmanager

from . import bench, notices, sources, tooling
from .board import error
from .db import transaction
from .runner import host
from .runner.objects import ObjectError

SOCKET = "/tmp/smat-runner.sock"


@contextmanager
def connect(bridge=None):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(5)
        sock.connect(SOCKET)
        with sock.makefile("rb") as stream:
            line = stream.readline(160).decode()
            identity = re.fullmatch(r"(sha256:[0-9a-f]{64})(?:/([0-9a-f]{64}))?\n", line)
            if not identity:
                raise ValueError("Invalid runner identity")
            image, network = identity.groups()
            if network != bridge:
                raise ValueError("Runner command network does not match the run grant")
            yield image, sock, stream


def identify(bridge=None):
    try:
        with connect(bridge) as (image, sock, stream):
            if bridge:
                sock.sendall(host.frame({"check_bridge": bridge}))
                if stream.readline(128) != host.frame({"state": "ready"}):
                    raise ValueError("Experimental bridge missing, changed or broker busy")
            return image
    except OSError:
        raise ValueError(
            "Execution requires a separate SMAT runner. Start bin/smat runner after smat up."
        ) from None


def check_recovery(task, state):
    # Once fenced for stop, supervision can only reconcile and clean up.
    # Do not require recreating a lost network (the ID cannot be reused).
    if state != "stopping" and task.runner and identify(task.bridge) != task.runner:
        raise ValueError("Recovery requires the original isolated runner image")


def captured(cur, run, key):
    cur.execute(
        "SELECT head,tree_id,result FROM command_jobs WHERE run_id=%s AND job_id=%s AND state='finished'",
        (run, key),
    )
    row = cur.fetchone()
    if not row or not (oid := json.loads(row["result"]).get("output_tree")):
        raise ValueError("No capture")
    return dict(row, output_tree=oid)


def list_jobs(cur, run, key=None, *, detail=False, limit=128):
    cur.execute(
        """SELECT job_id,owner_id,space,head,tree_id,command,cwd,seconds,state,result,
        operation,parameters,reserved_bytes,
        IF(w.network='bridge','bridge','offline') AS command_profile FROM command_jobs
        JOIN workbenches w USING(run_id)
        LEFT JOIN tool_requests USING(run_id,job_id)
        WHERE run_id=%s AND (%s IS NULL OR job_id=%s) ORDER BY seq DESC LIMIT %s""",
        (run, key, key, limit),
    )
    items = list(cur.fetchall())
    for item in items:
        result = json.loads(item.pop("result") or "{}")
        if item["operation"] == "acquire":
            del item["command_profile"]  # HTTPS acquisition is not a command.
        if item["operation"]:
            item["parameters"] = json.loads(item["parameters"])
        else:
            for field in ("operation", "parameters", "reserved_bytes"):
                del item[field]
        if not detail:
            result.pop("output", None)
        item.update(result)
    return items


def apply(cur, run, member, req, reply):
    if not isinstance(req, bench.Job):
        tool = reply.pop("_tool", None)
        if tool and "error" in tool:
            return tool
        if tool and tool["reserved"]:
            cur.execute(
                "SELECT COALESCE(SUM(reserved_bytes),0) AS used FROM tool_requests WHERE run_id=%s",
                (run,),
            )
            if cur.fetchone()["used"] + tool["reserved"] > tooling.RUN_BYTES:
                return error("LIMIT", "Acquisition reservations exceed run byte limit")
        row = reply["result"]
        cur.execute(
            "SELECT COUNT(*) AS n,SUM(state IN ('queued','running')) AS active FROM command_jobs WHERE run_id=%s",
            (run,),
        )
        counts = cur.fetchone()
        if counts["n"] >= 128:
            return error("LIMIT", "At most 128 total jobs per run")
        if (counts["active"] or 0) >= 2:
            reply = error("BUSY", "Two active jobs; retry after a completion")
            reply["error"]["retryable"] = True
            return reply
        cur.execute(
            """INSERT INTO command_jobs(run_id,job_id,owner_id,space,head,tree_id,command,cwd,seconds,capture,state)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'queued')""",
            (
                run,
                row["job"],
                member,
                row.get("space", "tooling"),
                row.get("head", ""),
                row.get("tree_id", ""),
                getattr(req, "command", ""),
                req.cwd if isinstance(req, bench.Execute) else "",
                req.seconds,
                isinstance(req, bench.Execute) and req.capture,
            ),
        )
        if tool:
            cur.execute(
                """INSERT INTO tool_requests(run_id,job_id,operation,parameters,reserved_bytes)
                VALUES (%s,%s,%s,%s,%s)""",
                (run, row["job"], tool["operation"], json.dumps(tool["parameters"]), tool["reserved"]),
            )
        return reply
    if req.cancel:
        cur.execute(
            "UPDATE command_jobs SET state='cancelled' WHERE run_id=%s AND owner_id=%s AND job_id=%s AND state IN ('queued','running')",
            (run, member, req.job),
        )
        if not cur.rowcount:
            return error("DENIED", "Cancel only your own active job")
    rows = list_jobs(cur, run, req.job, detail=bool(req.job), limit=16)
    if not req.job:
        for job in rows:
            job["command"] = job["command"][:256]
            job.pop("parameters", None)
        return {"result": {"jobs": rows}}
    return {"result": rows[0]} if rows else error("NOT_FOUND", "Unknown job")


def interrupt(cur, run):
    cur.execute(
        "UPDATE command_jobs SET state='interrupted' WHERE run_id=%s AND state IN ('queued','running')",
        (run,),
    )


def payload(task, run, job):
    data = {k: job[k] for k in ("command", "cwd", "seconds", "capture")}
    if job["operation"] in ("install", "inspect_metadata"):
        return data
    files = bench.export_files(task, job["tree_id"])
    data.update(files=files, head=None)
    if task.kind in ("git", "github"):
        with transaction() as cur:
            cur.execute("SELECT integrated FROM task_runs WHERE run_id=%s", (run,))
            refs = {"integration": cur.fetchone()["integrated"], "base": task.source}
            cur.execute(
                "SELECT member_id,tip FROM task_branches WHERE run_id=%s", (run,)
            )
            refs.update({"peer/" + r["member_id"]: r["tip"] for r in cur.fetchall()})
        heads = set(refs.values()) | {job["head"]}
        shallow = task.repo / "shallow"
        pack = bench.raw(
            task,
            "pack-objects",
            "--stdout",
            "--revs",
            data=("\n".join(heads) + "\n").encode(),
        )
        data.update(
            head=job["head"],
            refs=refs,
            pack=bench.encode(pack),
            shallow=shallow.read_text() if shallow.exists() else "",
        )
    return data


def active(run, key):
    with transaction() as cur:
        cur.execute(
            """SELECT j.state,r.deadline_ms FROM command_jobs j JOIN runs r USING(run_id)
            WHERE run_id=%s AND job_id=%s AND r.state='running'""", (run, key)
        )
        row = cur.fetchone()
        return bool(
            row and row["state"] == "running"
            and row["deadline_ms"] > time.time_ns() // 1_000_000
        )


@contextmanager
def request(task, run, job):
    data = payload(task, run, job)
    if task.bridge:
        data["bridge"] = task.bridge
    with connect(task.bridge) as (image, sock, stream):
        sock.settimeout(45)
        with tooling.inputs(task, job) as (params, size, parts):
            if task.runner != image or not active(run, job["job_id"]):
                raise ValueError("Changed runner or cancelled")
            sock.sendall(host.frame(data | params, size))
            for part in parts:
                sock.sendall(part)
        # Allow for both staging and sealing in addition to command time.
        overhead = 115
        if job["operation"] in ("install", "execute"):
            overhead = 2 * host.STAGE_SECONDS + 25
        until = time.monotonic() + job["seconds"] + overhead
        while not select.select([sock], [], [], 0.2)[0]:
            if time.monotonic() > until or not active(run, job["job_id"]):
                raise TimeoutError
        line, size = host.receive(stream.readline(host.MAX + 12))
        result = json.loads(line)
        if result["state"] in ("finished", "timeout") and result.get("command_network") != (
            "bridge" if task.bridge else "offline"
        ):
            raise ValueError("Unexpected command network")
        expect_prefix = (
            job["operation"] == "install"
            and result["state"] == "finished"
            and result.get("exit_code") == 0
        )
        if bool(size) != expect_prefix:
            raise ValueError("Unexpected installation result")
        if "files" in result:
            if task.access != "edit" or not job["capture"]:
                raise ValueError("Unexpected capture")
            result["output_tree"] = bench.import_files(
                task, result.pop("files"), data["files"]
            )
        yield result, host.chunks(stream, size) if size else None


def run_job(task, run, key):
    from .controller import lock

    with transaction() as cur:
        lock(cur, run)
        cur.execute(
            "UPDATE command_jobs SET state='running' WHERE run_id=%s AND job_id=%s AND state='queued'",
            (run, key),
        )
        if not cur.rowcount:
            return
        cur.execute(
            """SELECT j.*,r.operation,r.parameters FROM command_jobs j
            LEFT JOIN tool_requests r USING(run_id,job_id)
            WHERE run_id=%s AND job_id=%s""",
            (run, key),
        )
        job = cur.fetchone()
    try:
        def current():
            return active(run, key)

        if job["operation"] == "acquire":
            objects = tooling.store(task)
            with objects.locked(active=current):
                result = tooling.download(task, run, job, objects, current)
                publish(objects, run, job, result)
            return
        with request(task, run, job) as (result, installed):
            state = result.pop("state")
            if installed:
                objects = tooling.store(task)
                with objects.locked(active=current):
                    result["environment"] = key
                    result.update(objects.ingest_locked(installed))
                    publish(objects, run, job, result)
                return
    except (ObjectError, sources.TransferError) as exc:
        state = "failed"
        result = {"error": str(exc)}
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        state = "failed"
        if job["operation"] == "acquire":
            result = {"error": "Transfer failed. Check destination, type and byte limit."}
        elif job["operation"]:
            result = {"error": "Runner, capture or tooling failed. Check stored objects, integrity, size and quota."}
        else:
            result = {"error": "Runner, snapshot or capture failed. Check size, file types and working directory."}
    finish(run, job, state, result)


def publish(objects, run, job, result):
    """The object lock spans publication so cancellation can discard new bytes."""
    if not finish(run, job, "finished", result) and result["stored"]:
        objects.target(result["sha256"]).unlink()


def finish(run, job, state, result):
    from .controller import lock

    key = job["job_id"]
    with transaction() as cur:
        row = lock(cur, run)
        if row["state"] != "running" or row["deadline_ms"] <= time.time_ns() // 1_000_000:
            return
        cur.execute(
            "UPDATE command_jobs SET state=%s,result=%s WHERE run_id=%s AND job_id=%s AND state='running'",
            (state, json.dumps(result), run, key),
        )
        if not cur.rowcount:
            return
        cur.execute(
            "SELECT member_id FROM members WHERE run_id=%s AND state IN ('active','suspending','waiting','resuming','wake_pending') ORDER BY (member_id=%s) DESC LIMIT 1",
            (run, job["owner_id"]),
        )
        if recipient := cur.fetchone():
            notices.completed_job(cur, run, recipient["member_id"], job, state, result)
        return True


def start(task, run, key):
    threading.Thread(target=run_job, args=(task, run, key), daemon=True).start()
