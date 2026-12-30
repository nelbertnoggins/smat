"""Run-scoped command receipts. No local fallback when the broker is absent."""

import json
import re
import select
import socket
import subprocess
import threading
import time
from contextlib import contextmanager

from . import bench
from .board import error
from .db import transaction

SOCKET = "/tmp/smat-runner.sock"
MAX = 48 * 1024 * 1024


@contextmanager
def connect():
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(5)
        sock.connect(SOCKET)
        with sock.makefile("rb") as stream:
            image = stream.readline(80).decode().strip()
            if not re.fullmatch("sha256:[0-9a-f]{64}", image):
                raise ValueError("Invalid runner identity")
            yield image, sock, stream


def identify():
    try:
        with connect() as (image, _, __):
            return image
    except OSError:
        raise ValueError(
            "Execution requires a separate SMAT runner. Start bin/smat runner after smat up."
        ) from None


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
        """SELECT job_id,owner_id,space,head,tree_id,command,cwd,seconds,state,result FROM command_jobs
        WHERE run_id=%s AND (%s IS NULL OR job_id=%s) ORDER BY seq DESC LIMIT %s""",
        (run, key, key, limit),
    )
    items = list(cur.fetchall())
    for item in items:
        result = json.loads(item.pop("result") or "{}")
        if not detail:
            result.pop("output", None)
        item.update(result)
    return items


def apply(cur, run, member, req, reply):
    if isinstance(req, bench.Execute):
        row = reply["result"]
        cur.execute(
            "SELECT COUNT(*) AS n,SUM(state IN ('queued','running')) AS active FROM command_jobs WHERE run_id=%s",
            (run,),
        )
        counts = cur.fetchone()
        if counts["n"] >= 128 or (counts["active"] or 0) >= 2:
            return error("LIMIT", "At most 2 active jobs and 128 total per run")
        cur.execute(
            """INSERT INTO command_jobs(run_id,job_id,owner_id,space,head,tree_id,command,cwd,seconds,capture,state)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'queued')""",
            (
                run,
                row["job"],
                member,
                row["space"],
                row["head"],
                row["tree_id"],
                req.command,
                req.cwd,
                req.seconds,
                req.capture,
            ),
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
        return {"result": {"jobs": rows}}
    return {"result": rows[0]} if rows else error("NOT_FOUND", "Unknown job")


def interrupt(cur, run):
    cur.execute(
        "UPDATE command_jobs SET state='interrupted' WHERE run_id=%s AND state IN ('queued','running')",
        (run,),
    )


def payload(task, run, job):
    files = bench.export_files(task, job["tree_id"])
    data = {k: job[k] for k in ("command", "cwd", "seconds", "capture")}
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
            "SELECT state FROM command_jobs WHERE run_id=%s AND job_id=%s", (run, key)
        )
        return cur.fetchone()["state"] == "running"


def request(task, run, job):
    data = payload(task, run, job)
    message = json.dumps(data).encode() + b"\n"
    if len(message) > MAX:
        raise ValueError("Too large")
    with connect() as (image, sock, stream):
        if task.runner != image or not active(run, job["job_id"]):
            raise ValueError("Changed runner or cancelled")
        sock.sendall(message)
        until = time.monotonic() + job["seconds"] + 55
        while not select.select([sock], [], [], 0.2)[0]:
            if time.monotonic() > until or not active(run, job["job_id"]):
                raise TimeoutError
        result = json.loads(stream.readline(MAX + 1))
    if "files" in result:
        if task.access != "edit" or not job["capture"]:
            raise ValueError("Unexpected capture")
        result["output_tree"] = bench.import_files(
            task, result.pop("files"), data["files"]
        )
    return result


def run_job(task, run, key):
    from .controller import lock
    from .peers import enqueue

    with transaction() as cur:
        lock(cur, run)
        cur.execute(
            "UPDATE command_jobs SET state='running' WHERE run_id=%s AND job_id=%s AND state='queued'",
            (run, key),
        )
        if not cur.rowcount:
            return
        cur.execute(
            "SELECT * FROM command_jobs WHERE run_id=%s AND job_id=%s", (run, key)
        )
        job = cur.fetchone()
    try:
        result = request(task, run, job)
        state = result.pop("state")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        state, result = (
            "failed",
            {
                "error": "Runner, snapshot or capture failed. Check size, file types and working directory."
            },
        )
    with transaction() as cur:
        row = lock(cur, run)
        if row["state"] != "running":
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
            enqueue(
                cur,
                run,
                recipient["member_id"],
                "job",
                json.dumps({"job": key, "state": state, "read_with": "job"}),
            )


def start(task, run, key):
    threading.Thread(target=run_job, args=(task, run, key), daemon=True).start()
