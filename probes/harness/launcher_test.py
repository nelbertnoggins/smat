"""Exercise the host launcher against a disposable bind root and offline MySQL."""

import json
import os
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from probes.copilot.probe import check

LAUNCHER = Path(__file__).resolve().parents[2] / "bin/smat"


@contextmanager
def environment(network, password):
    base = os.getenv("SMAT_BIND_ROOT", "").partition("=")[0] or None
    with tempfile.TemporaryDirectory(prefix="stage11-", dir=base) as root:
        work = Path(root) / "work"
        work.mkdir(mode=0o755)
        home = Path(root) / "home"
        home.mkdir(mode=0o700)
        # Linux Docker bind mounts use the host's numeric IDs. Never chmod or
        # chown the operator's existing mounts.
        if os.getuid() == 0:
            os.chown(home, 10001, 10001)
        env = {k: v for k, v in os.environ.items() if not k.startswith("SMAT_")}
        env.update(
            SMAT_APP=network,
            SMAT_NETWORK=network,
            SMAT_HOME=str(home),
            SMAT_WORK=str(work),
            SMAT_DB_HOST="mysql",
            SMAT_DB_PASSWORD=password,
            SMAT_BIND_ROOT=os.getenv("SMAT_BIND_ROOT", ""),
        )

        yield env


def run(network, password):
    with environment(network, password) as env:
        work = Path(env["SMAT_WORK"])
        home = Path(env["SMAT_HOME"])
        runner = os.getenv("SMAT_TEST_RUNNER") == "1"
        broker = None

        def cli(*args):
            return subprocess.check_output(
                [LAUNCHER, *args], env=env, timeout=65, text=True
            )

        def chat(*args):
            return json.loads(
                subprocess.check_output(
                    [
                        "docker",
                        "exec",
                        network,
                        "python",
                        "-m",
                        "probes.harness.skill_scenario",
                        *args,
                    ],
                    text=True,
                    timeout=60,
                )
            )

        def wait_for(run, key, value):
            until = time.monotonic() + 40
            while time.monotonic() < until:
                data = json.loads(cli("summary", run))
                if data[key] == value:
                    return data
                if data["state"] == "stopped":
                    break
                time.sleep(0.25)
            raise RuntimeError(f"Expected {key}={value} but got {data}")

        sample = home / "existing-data"
        sample.write_text("preserve")
        attempted = subprocess.run(
            [LAUNCHER, "init"], check=False, capture_output=True, env=env
        )
        check(
            attempted.returncode != 0 and not (home / ".smat-home").exists(),
            "Unrequested home adoption",
        )
        cli("init", "--adopt-dedicated-home")
        check(sample.read_text() == "preserve", "Modified existing data")
        cli("init")
        try:
            cli("up")
            if runner:
                broker = subprocess.Popen([LAUNCHER, "runner"], env=env)
                for scenario in ("workbench_scenario", "tooling_scenario"):
                    subprocess.run(
                        [
                            "docker",
                            "exec",
                            network,
                            "python",
                            "-m",
                            "probes.harness." + scenario,
                        ],
                        timeout=55,
                        check=True,
                    )
            config = home / "config.toml"
            config.write_text(
                'provider = "scripted"\naccess = "edit"\napproval = "manual"\nconcurrent = 3\n'
                + (
                    'execution="isolated"\nlayout="mine"\nseconds=600\n'
                    if runner
                    else ""
                )
            )
            if os.getuid() == 0:
                os.chown(config, 10001, 10001)
            task = json.loads(cli("start", "Review local reports. No changes."))
            check(
                task["access"] == "edit" and task["approval"] == "manual",
                "Missing configured policy",
            )
            if runner:
                check(
                    task["runner"].startswith("sha256:") and task["layout"] == "mine",
                    "Runner defaults not loaded",
                )
            wait_for(task["run_id"], "state", "stopped")
            record = json.loads(cli("export", task["run_id"]))
            check(
                record["goal"] == "Review local reports. No changes."
                and record["limits"]["concurrent_limit"] == 3,
                "Missing task or limits",
            )
            follow = json.loads(
                cli(
                    "continue",
                    "--continue-from",
                    task["run_id"],
                    "--access",
                    "review",
                    "--approval",
                    "never",
                    "--execution",
                    "none",
                    "--layout",
                    "shared",
                    "Check again",
                )
            )
            check(
                follow["access"] == "review"
                and follow["approval"] == "never"
                and not follow["runner"]
                and follow["layout"] == "shared",
                "Missing CLI override",
            )
            wait_for(follow["run_id"], "state", "stopped")
            first = chat()
            run = first["run_id"]
            check(
                json.loads(cli("list"))[0]["run_id"] == run,
                "Missing run after disconnect",
            )
            blocked = wait_for(run, "outcome", "decision_required")
            check(
                blocked["state"] == "running"
                and blocked["approval"] == "never"
                and blocked["access"] == "review",
                "Missing decision",
            )
            cli("pause", run)
            wait_for(run, "state", "paused")
            question = blocked["questions"][0]["report_id"]
            cli("steer", run, "--question", question, "--text", "Use Markdown")
            cli("resume", run)
            finished = json.loads(cli("follow", run).splitlines()[-1])
            check(
                finished["state"] == "stopped"
                and not finished["questions"]
                and finished["peer_verification"]
                and finished["artifacts"][0]["version"] == 1,
                "Unfinished example",
            )
            check(
                "PRIVATE_LAUNCHER_ONLY" not in cli("export", run),
                "Launcher context copied",
            )
            second = chat(run)
            result = wait_for(second["run_id"], "state", "stopped")
            check(
                result["task_id"] == first["task_id"]
                and result["previous_run"] == run
                and result["members"] != finished["members"]
                and result["artifacts"] == finished["artifacts"]
                and result["stop_reason"] == "turn_complete",
                "Continuation lost task state",
            )
            check(not list(work.iterdir()), "Wrote to work mount")
            print(
                "PASS /smat → disconnected CLI → decision → second chat; same task, new run and team"
            )
        finally:
            cli("down")
            if broker:
                broker.wait(timeout=10)
