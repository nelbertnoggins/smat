"""Stage 8: two-volume application replacement and private MySQL, no internet."""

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


def run():
    image = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
    print("Application image:", image, flush=True)
    network = "smat-stage8-" + uuid4().hex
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
            "mysql:8.4",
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
        args = options(*stack.enter_context(mounts(None, None)))
        args.remove("--network=none")
        for phase in ("prepare", "replace", "finish"):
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
                "probes.harness.process_scenario",
                phase,
                SMAT_DB_PASSWORD=password,
            )
            try:
                if phase == "prepare":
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
    run()
