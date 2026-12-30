"""Launch and replace a locked-down application container with disposable data."""

import argparse
import json
import subprocess
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from probes.copilot.probe import check, docker, volume

from .build import IMAGE


def options(home, work):
    return [
        "--init",
        "--read-only",
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--cpus=2",
        "--memory=2g",
        "--pids-limit=256",
        "--tmpfs=/tmp:rw,size=256m,mode=1777",
        "--mount",
        home + ",dst=/smat-home",
        "--mount",
        work + ",dst=/work",
    ]


@contextmanager
def mounts(root, daemon_root):
    with ExitStack() as stack:
        sources = []
        for name in ("smat-home", "work"):
            if root is None:
                src = stack.enter_context(volume())
                sources.append("type=volume,src=" + src)
            else:
                directory = root.resolve(strict=True) / name
                check(
                    directory.is_dir() and not directory.is_symlink(),
                    "Missing or linked mount parent",
                )
                local = Path(
                    stack.enter_context(
                        TemporaryDirectory(prefix="stage7-", dir=directory)
                    )
                )
                # Nested Docker clients can see the parent at a different path.
                dest = (daemon_root or root.resolve()) / name / local.name
                check(
                    dest.is_absolute() and "," not in str(dest), "Invalid daemon path"
                )
                sources.append("type=bind,src=" + str(dest))
        yield sources


def run(root=None, daemon_root=None):
    image = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
    print("Application image:", image, flush=True)
    with mounts(root, daemon_root) as sources:
        for phase in ("start", "restore"):
            cid = docker(
                "create",
                "--name",
                "smat-stage7-" + uuid4().hex,
                *options(*sources),
                image,
                phase,
            )
            try:
                config = json.loads(docker("inspect", cid))[0]
                host = config["HostConfig"]
                check(
                    not host["Privileged"]
                    and not host["PortBindings"]
                    and host["NetworkMode"] == "none",
                    "Unsafe container configuration",
                )
                check(
                    {m["Destination"] for m in config["Mounts"]}
                    == {"/work", "/smat-home"},
                    "Unexpected mount",
                )
                print(phase, cid, flush=True)
                subprocess.run(["docker", "start", "-a", cid], check=True, timeout=120)
                check(
                    docker("inspect", "--format", "{{.State.ExitCode}}", cid) == "0",
                    "Probe failed",
                )
            finally:
                docker("rm", "-f", cid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bind-root",
        type=Path,
        help="Parent of dedicated smat-home and work directories; default: Docker volumes",
    )
    parser.add_argument(
        "--daemon-root",
        type=Path,
        help="Same parent as seen by a sibling Docker daemon",
    )
    args = parser.parse_args()
    if args.daemon_root and not args.bind_root:
        parser.error("--daemon-root requires --bind-root")
    run(args.bind_root, args.daemon_root)
