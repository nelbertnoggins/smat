"""Disposable host side of the Stage 11.2 offline capacity preflight."""

import base64
import json
import socket
import subprocess
from pathlib import Path

from probes.copilot.probe import check, docker
from smat.runner.host import execute

from .launcher_test import LAUNCHER, environment


def counters(container):
    data = docker(
        "exec",
        container,
        "sh",
        "-c",
        'cd /sys/fs/cgroup && echo memory $(cat memory.peak) && echo pids $(cat pids.peak) && cat cpu.stat memory.events && echo denied $(cut -d" " -f2 pids.events)',
    )
    stats = dict(line.split() for line in data.splitlines())
    print(
        "Cgroup peaks/events:",
        {
            k: int(stats[k])
            for k in (
                "memory",
                "pids",
                "nr_periods",
                "nr_throttled",
                "throttled_usec",
                "oom",
                "oom_kill",
                "denied",
            )
        },
        flush=True,
    )
    check(
        not any(int(stats[k]) for k in ("oom", "oom_kill", "denied")),
        "Resource exhaustion",
    )


def toolchain(image):
    sample = b'package main\nimport "fmt"\nfunc main() { fmt.Println("hello") }\n'
    job = dict(
        files={"main.go": ["100644", base64.b64encode(sample).decode()]},
        head=None,
        cwd=".",
        capture=False,
        seconds=60,
        command='command -v go >/dev/null || { echo "blocked: toolchain"; exit 0; }; '
        "export GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local; go version && go build -o hello main.go && ./hello",
    )
    a, b = socket.socketpair()
    with a, b:
        result = execute(a, image, job)
    check(
        result.get("exit_code") == 0
        and (
            result["output"] == "blocked: toolchain\n"
            or result["output"].endswith("\nhello\n")
        ),
        "Go check failed",
    )
    print("Go:", result["output"].strip(), flush=True)


def run(network, password, image, db):
    runner = docker("image", "inspect", "--format", "{{.Id}}", "smat-runner:1")
    print(
        "Engine CPUs / bytes:",
        docker("info", "--format", "{{.NCPU}} {{.MemTotal}}"),
        flush=True,
    )
    toolchain(runner)
    with environment(network, password) as env:
        env["SMAT_IMAGE"] = image
        work = Path(env["SMAT_WORK"])
        (work / "example.txt").write_text("Offline input.\n")

        def cli(*args):
            return subprocess.check_output(
                [LAUNCHER, *args], env=env, text=True, timeout=65
            ).strip()

        cli("init")
        digests = []
        for phase in ("defaults", "pause", "resume"):
            if phase != "defaults":
                env.update(
                    SMAT_APP_CPUS="4", SMAT_APP_MEMORY_GIB="4", SMAT_APP_PIDS="512"
                )
            broker = None
            try:
                report = cli("up")
                print(phase, report, flush=True)
                expected = (
                    "cpus=2 memory_bytes=2147483648 pids=256"
                    if phase == "defaults"
                    else "cpus=4 memory_bytes=4294967296 pids=512"
                )
                check(report.endswith(expected), "Unexpected effective resource limits")
                if phase != "resume":
                    # Exercise the real CLI defaults without supplying team settings.
                    task = json.loads(
                        cli("start", "--provider", "scripted", "Check defaults.")
                    )
                    run_id = task["run_id"]
                    cli("follow", run_id)
                    row = json.loads(cli("export", run_id))
                    check(
                        row["limits"]
                        == dict(initial_count=1, concurrent_limit=2, cumulative_limit=3)
                        and len(row["members"]) == 1
                        and row["stop_reason"] == "turn_complete",
                        "Application limits changed launcher defaults",
                    )
                broker = subprocess.Popen([LAUNCHER, "runner"], env=env)
                out = subprocess.check_output(
                    [
                        "docker",
                        "exec",
                        network,
                        "python",
                        "-u",
                        "-m",
                        "probes.harness.capacity_scenario",
                        phase,
                        runner,
                    ],
                    text=True,
                    timeout=180,
                )
                print(out, flush=True)
                digests.extend(
                    line for line in out.splitlines() if line.startswith("Guidance:")
                )
                # docker-init, application service and broker relay only.
                check(
                    len(docker("top", network, "-o", "pid").splitlines()) == 4,
                    "Leaked process",
                )
            finally:
                try:
                    counters(network)
                finally:
                    cli("down")
                    if broker:
                        broker.wait(timeout=15)
        print("MySQL:", flush=True)
        counters(db)
        check(
            len(digests) == 2 and digests[0] == digests[1],
            "Resource-dependent guidance",
        )
        print("PASS unchanged prompts and membership; peers cleaned up")
