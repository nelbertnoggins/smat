"""Run one half of the two-container replacement test, with disposable mounts only."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from probes.copilot.probe import check
from smat.handoff import Entry, kickoff
from smat.supervisor import VERSION

from .fixture import profile
from .peer import ROOT, peer

HOME = Path("/smat-home")
WORK = Path("/work")
STATE = ROOT / "checkpoint.json"


def run(*args, cwd=ROOT):
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


def boundary():
    check(
        os.getuid() == os.getgid() == 10001 and Path.home() == HOME,
        "Wrong user or home",
    )
    check(
        not any(
            key.startswith(
                ("COPILOT_", "GH_TOKEN", "GITHUB_", "OPENAI_", "SSH_", "DOCKER_")
            )
            for key in os.environ
        ),
        "Inherited credentials or provider settings",
    )
    check(not Path("/var/run/docker.sock").exists(), "Docker socket present")
    check(os.statvfs("/opt/smat").f_flag & os.ST_RDONLY, "Writable application")
    status = dict(
        line.split(":", 1)
        for line in Path("/proc/self/status").read_text().splitlines()
    )
    check(
        int(status["NoNewPrivs"]) == 1 and int(status["CapBnd"], 16) == 0,
        "Unsafe privileges",
    )
    limits = Path("/sys/fs/cgroup")
    check(
        int((limits / "memory.max").read_text()) == 2**31
        and int((limits / "pids.max").read_text()) == 256,
        "Wrong resource limits",
    )
    quota, period = map(int, (limits / "cpu.max").read_text().split())
    check(quota == 2 * period, "Wrong CPU quota")
    for path in (HOME, WORK, Path("/tmp")):
        probe = path / (".check-" + uuid4().hex)
        probe.touch(exist_ok=False)
        probe.unlink()
        print(
            f"{path} writable as 10001:10001; owner {path.stat().st_uid}:{path.stat().st_gid}"
        )
    print(
        "PASS boundary: read-only root, no capabilities, no privilege escalation, 2 CPUs, 2 GiB, 256 PIDs"
    )


def setup():
    check(
        not any(HOME.iterdir()) and not any(WORK.iterdir()),
        "Use empty disposable mounts",
    )
    ROOT.mkdir(parents=True)
    for tool in ["python", "node", "git", "gh", "curl", "jq", "copilot"]:
        print(run(tool, "--version").splitlines()[0])
    try:
        profile("invalid", 1)
    except ValueError:
        print("PASS invalid profile rejected; scripted loopback only, Copilot", VERSION)
    else:
        raise RuntimeError("Invalid route accepted")
    result = subprocess.run(
        ["gh", "issue", "view", "734", "-R", "microsoft/FreeHand", "--json", "number"],
        capture_output=True,
        check=False,
    )
    check(
        result.returncode and b"gh auth login" in result.stderr,
        "Expected GitHub sign-in requirement",
    )
    print("PASS gh issue read rejected: sign-in required")
    (WORK / "objective").write_text("SHARED")
    run("git", "init", "-q", "-b", "main", "source")
    run(
        "git",
        "-C",
        "source",
        "-c",
        "user.name=Probe",
        "-c",
        "user.email=probe@example.invalid",
        "commit",
        "--allow-empty",
        "-qm",
        "start",
    )


def tree(name):
    run("git", "-C", "source", "worktree", "add", "-q", "-b", name, "../" + name)
    (ROOT / name / "private").write_text("PRIVATE_" + name)


def receipt(action, name, batch):
    run(
        "node",
        "probes/harness/receipts.mts",
        action,
        ROOT / "receipts" / name,
        batch,
        cwd="/opt/smat",
    )


async def checkpoint(client, batch):
    await client.turn("SUSPEND")
    return {"sid": client.sid, "wait": client.channel.wait, "batch": batch}


def verify_journal(name, state):
    journal = HOME / ".copilot/session-state" / state["sid"] / "events.jsonl"
    with journal.open() as file:
        entries = [json.loads(line) for line in file]
        os.fsync(file.fileno())
    check(
        any(
            e["type"] == "tool.execution_complete"
            and e["data"].get("success")
            and state["wait"]["wait_id"] in e["data"]["result"]["content"]
            for e in entries
        ),
        "Missing wait journal for " + name,
    )


async def start():
    setup()
    tree("A")
    saved = {}
    async with peer("A") as a:
        public = (WORK / "objective").read_text()
        answer = await a.turn(public)
        await a.turn("RECRUIT PRIVATE_A")
        [(name, request)] = a.channel.calls
        check(name == "recruit", "Expected recruitment")
        intro = kickoff(
            request.handoff,
            request.context,
            history=(
                Entry("user", public, True),
                Entry("assistant", answer, True),
                Entry("user", "RECRUIT PRIVATE_A"),
            ),
            max_bytes=1024,
        )
        tree("B")
        async with peer("B") as b:
            check(
                a.sid != b.sid and a.process.returncode is None, "Not two live sessions"
            )
            await b.turn(intro)
            b_batch = str(uuid4())
            receipt("record", "B", b_batch)
            body = json.dumps(b.channel.requests[-1])
            check(
                all(marker in body for marker in (public, answer, request.handoff)),
                "Missing quoted handoff",
            )
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(a.turn("DENY"))
                tasks.create_task(b.turn("SEND PRIVATE_B"))
            check(
                a.denied == 1 and len(a.channel.calls) == 1,
                "Permission denial not enforced",
            )
            [(name, message)] = b.channel.calls
            check(name == "send", "Expected private message")
            print(
                "PASS concurrent ACP sessions, approved handoff, MCP permission denied, no shell/subagent tools advertised"
            )
            saved["B"] = await checkpoint(b, b_batch)
        verify_journal("B", saved["B"])
        await a.turn(message.text)
        check(
            message.text in json.dumps(a.channel.requests[-1]),
            "Missing direct delivery",
        )
        dm_batch = str(uuid4())
        receipt("record", "A", dm_batch)
        saved["A"] = await checkpoint(a, dm_batch)
    verify_journal("A", saved["A"])
    print(
        "PASS independent exit, wait journals; late requests: "
        f"A (immediate)={a.channel.late}, B (100 ms delay)={b.channel.late}",
    )
    with STATE.open("x") as f:
        json.dump(saved, f)
        f.flush()
        os.fsync(f.fileno())


async def restore(name, state):
    check(
        run("git", "branch", "--show-current", cwd=ROOT / name) == name
        and (ROOT / name / "private").read_text() == "PRIVATE_" + name,
        "Lost worktree",
    )
    verify_journal(name, state)
    receipt("verify", name, state["batch"])
    async with peer(name, state) as client:
        check(not client.channel.requests, "Inference during reload")
        await client.turn("WAKE_" + name)
        [messages] = client.channel.requests
        body = json.dumps(messages)
        check(
            "PRIVATE_" + name in body
            and "WAKE_" + name in body
            and state["wait"]["wait_id"] in body,
            "Lost session context",
        )
        # The sender also sees its outbound tool arguments, never the inbound prompt.
        check(
            any(m["role"] == "user" and "HANDOFF_B" in m["content"] for m in messages)
            == (name == "B"),
            "Wrong handoff recipient",
        )
        check(
            any(m["role"] == "user" and "DIRECT_TO_A" in m["content"] for m in messages)
            == (name == "A"),
            "Wrong message recipient",
        )
        print(
            "PASS cold reload: session, worktree, wait result, DM and completion receipt:",
            name,
            client.sid,
        )


async def main(phase):
    os.umask(0o077)
    boundary()
    if phase == "start":
        await start()
    elif phase == "restore":
        check((WORK / "objective").read_text() == "SHARED", "Missing task mount")
        saved = json.loads(STATE.read_text())
        async with asyncio.TaskGroup() as tasks:
            for name in ("A", "B"):
                tasks.create_task(restore(name, saved[name]))
    else:
        raise ValueError("Unknown phase")
    children = [
        p.name
        for p in Path("/proc").glob("[0-9]*")
        if int(p.name) not in (1, os.getpid())
    ]
    check(not children, "Unreaped children: " + str(children))
    print("PASS no remaining child processes")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
