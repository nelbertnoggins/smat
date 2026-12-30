"""Stages 8–11: two-volume application replacement and private MySQL, no internet."""

import argparse
import os
import secrets
import subprocess
import time
from contextlib import ExitStack
from uuid import uuid4

from probes.copilot.probe import check, docker

from .build import IMAGE
from .probe import mounts, options


def wait_for(cid, marker):
    for _ in range(180):
        if marker in subprocess.check_output(
            ["docker", "logs", cid], text=True, stderr=subprocess.STDOUT, timeout=10
        ):
            return
        if docker("inspect", "--format", "{{.State.Running}}", cid) != "true":
            break
        time.sleep(0.1)
    raise RuntimeError("Did not reach " + marker)


def run(*, tasks=False, github=False, launcher=False, capacity=False):
    image = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
    print("Application image:", image, flush=True)
    stage = 11 if launcher or capacity else 10 if github else 9 if tasks else 8
    network = f"smat-stage{stage}-" + uuid4().hex
    password = secrets.token_hex(32)

    def start(*args, **env):
        return subprocess.check_output(
            ["docker", "run", "-d", "--network", network, *args],
            env=os.environ | env,
            text=True,
            timeout=60,
        ).strip()

    with ExitStack() as stack:
        docker("network", "create", "--internal", network)
        stack.callback(docker, "network", "rm", network)
        mysql = "mysql:8.4"
        if capacity:
            mysql = docker("image", "inspect", "--format", "{{.Id}}", mysql)
            print("Database image:", mysql, flush=True)
        db = start(
            "--network-alias",
            "mysql",
            "-e",
            "MYSQL_RANDOM_ROOT_PASSWORD=yes",
            "-e",
            "MYSQL_DATABASE=smat",
            "-e",
            "MYSQL_USER=smat",
            "-e",
            "MYSQL_PASSWORD",
            mysql,
            MYSQL_PASSWORD=password,
        )
        stack.callback(docker, "rm", "-fv", db)
        for _ in range(60):
            if (
                subprocess.call(
                    ["docker", "exec", db, "mysqladmin", "ping", "-h127.0.0.1"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                == 0
            ):
                break
            time.sleep(1)
        else:
            raise RuntimeError("MySQL not ready")
        if capacity:
            from .capacity_test import run as preflight

            return preflight(network, password, image, db)
        if launcher:
            from .launcher_test import run as launch

            return launch(network, password)
        home, work = stack.enter_context(mounts(None, None))
        phases = (
            ("github",)
            if github
            else (
                ("report", "continue", "integrate", "recover")
                if tasks
                else ("prepare", "replace", "finish")
            )
        )
        for phase in phases:
            if phase == "integrate":
                work += ",readonly"
            args = options(home, work)
            args.remove("--network=none")
            cid = start(
                *args,
                "-e",
                "SMAT_DB_PASSWORD",
                "-e",
                "SMAT_DB_HOST=mysql",
                "-e",
                "SMAT_IMAGE_ID=" + image,
                "--entrypoint",
                "python",
                image,
                "-u",
                "-m",
                "probes.harness.github_scenario"
                if github
                else "probes.harness.task_scenario"
                if tasks
                else "probes.harness.process_scenario",
                phase,
                SMAT_DB_PASSWORD=password,
            )
            try:
                if phase in ("prepare", "integrate"):
                    wait_for(cid, "READY restart")
                    docker("kill", cid)
                    expected = "137"
                else:
                    if phase == "replace":
                        wait_for(cid, "READY replace")
                        docker("stop", "-t", "15", cid)
                    expected = "0"
                check(
                    docker("wait", cid) == expected,
                    "Unexpected application exit: " + phase,
                )
            finally:
                try:
                    print(docker("logs", cid), flush=True)
                finally:
                    docker("rm", "-f", cid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--github", action="store_true", help="Run the Stage 10 offline GitHub scenario"
    )
    mode.add_argument(
        "--launcher", action="store_true", help="Run the Stage 11 two-chat scenario"
    )
    mode.add_argument("--tasks", action="store_true", help="Run the Stage 9 scenarios")
    mode.add_argument(
        "--capacity",
        action="store_true",
        help="Stage 11.2 offline resource and recruitment checks",
    )
    run(**vars(parser.parse_args()))
