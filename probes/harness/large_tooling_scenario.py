"""Opt-in offline capacity check through a real broker. No remote data or inference."""

import argparse
import hashlib
import time
from unittest.mock import patch

from probes.copilot.probe import check
from smat import jobs, tooling
from smat.acquisition import Acquisition, Origins, Tooling
from smat.process_runtime import HOME
from smat.workspaces import Task

from .mkdocs_scenario import Peer, concurrent
from .pyyaml_scenario import OFFLINE, WORK

SIZE = 512 * 1024**2
BLOCK = bytes(65536)


def body():
    yield b"HTTP/2 200\r\nContent-Type: application/octet-stream\r\n\r\n"
    for _ in range(SIZE // len(BLOCK)):
        yield BLOCK


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--allow-large-fixture", action="store_true", required=True)
    cli.parse_args()
    check(not list(WORK.iterdir()), "Use an empty disposable workspace")
    task = Task.new(
        WORK, HOME, kind="output", access="review", runner=jobs.identify(),
        acquisition=Acquisition(tooling=Origins(policy="custom", allow=["fixture.invalid"])),
        tooling=Tooling(acquire=True, install=True, reuse=True),
    )
    sha = hashlib.sha256()
    for _ in range(SIZE // len(BLOCK)):
        sha.update(BLOCK)
    pin = sha.hexdigest()
    for _ in range(SIZE // len(BLOCK)):
        sha.update(BLOCK)
    peer = Peer(task)
    try:
        # Replace the HTTP exchange only. Keep byte checks, hashing and receipts.
        with patch("smat.sources._request", return_value=body()):
            acquired = peer.job(
                "acquire", url="https://fixture.invalid/synthetic.bin", max_bytes=SIZE, sha256=pin,
            )
        check(acquired["size"] == SIZE and acquired["stored"], "Expected cold input")
        start = time.monotonic()
        saved = peer.job(
            "install", files={"input": acquired["job_id"]},
            command=OFFLINE + "mkdir /tmp/smat-tools; cat input input > /tmp/smat-tools/double",
        )
        check(saved["state"] == "finished" and saved["size"] > SIZE * 2, "Wrong prefix")
        print("installed bytes including framing", saved["size"],
              "wall s", round(time.monotonic() - start, 3))
        tooling.store(task).remove(pin)
        concurrent(peer, saved["environment"], OFFLINE + f'''
            test ! -d /tmp/inputs
            cd /tmp/smat-tools
            echo '{sha.hexdigest()}  double' | sha256sum -c -
        ''')
    finally:
        peer.stop()
        purged = tooling.reconcile(task, purge_run=peer.run)
    check(purged["removed_objects"] == 1 and purged["removed_bytes"] == saved["size"], "Bad purge")
    print("purged", purged["removed_bytes"])
    print("PASS: full-size synthetic input, installation and parallel offline reuse")


if __name__ == "__main__":
    main()
