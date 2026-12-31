"""Opt-in Harbor capacity check. Scripted controller calls, no model or publication."""

import argparse
import json
import os
import re
import resource
import time
from pathlib import Path
from uuid import uuid4

from probes.copilot.probe import check
from smat import jobs, tooling
from smat.acquisition import Acquisition, Origins, Tooling
from smat.controller import Controller
from smat.direct import Profile
from smat.git import git
from smat.process_runtime import HOME
from smat.runner import prefix
from smat.workspaces import Task

from .pyyaml_scenario import OFFLINE, WORK

HANDOFF = "3e78f21ab3226f6ef9ca5aad99aca07472a64fff43e98544a3f88bb037352705"
TREE = "70014def5f19dd87364568a522beb14cb45f98a8739512beca9dc15770e72a04"
PINS = json.loads(Path(__file__).with_name("mkdocs-wheels.json").read_text())
BASELINE = OFFLINE + '''python -I - <<'PYTHON'
import importlib.util, platform, shutil, sys
assert sys.implementation.cache_tag == 'cpython-312' and platform.machine() == 'aarch64'
assert importlib.util.find_spec('mkdocs') is None and not shutil.which('mkdocs')
print('missing')
PYTHON'''
INSPECT = OFFLINE + '''test ! -e /tmp/task
python -I - <<'PYTHON'
import json, pathlib
for path in sorted(pathlib.Path('.').glob('*.json')):
    rows = json.loads(path.read_text())['urls']
    wheel, = (r for r in rows if r['filename'] == path.stem)
    assert wheel['packagetype'] == 'bdist_wheel' and not wheel['yanked']
    print(json.dumps([path.stem, wheel['size'], wheel['digests']['sha256'], wheel['url']]))
PYTHON'''
INSTALL = OFFLINE + '''test ! -e /tmp/task
python -I -m pip --isolated install --no-index --find-links=. --only-binary=:all: \\
    --ignore-installed --no-cache-dir --no-compile --target /tmp/smat-tools mkdocs==1.6.1
python -I - <<'PYTHON'
import importlib.metadata, json, pathlib
root = pathlib.Path('/tmp/smat-tools')
files = [p for p in root.rglob('*') if p.is_file()]
assert all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in root.rglob('*'))
assert all(p.stat().st_nlink == 1 for p in files)
assert all(len(p.relative_to(root).as_posix().encode()) <= 256 for p in files)
versions = {d.name.lower().replace('_','-'): d.version
            for d in importlib.metadata.distributions(path=[str(root)])}
print(json.dumps(dict(versions=versions, files=len(files),
                      payload=sum(p.stat().st_size for p in files),
                      paths=sum(len(p.relative_to(root).as_posix().encode()) for p in files))))
PYTHON'''


RENDER = OFFLINE + '''python -m mkdocs --version
mkdir -p /tmp/pilot/docs
cp product-docs/current/exports.md /tmp/pilot/docs/index.md
cd /tmp/pilot
printf 'site_name: Offline control\\nplugins: []\\n' > mkdocs.yml
SOURCE_DATE_EPOCH=1700000000 python -m mkdocs build --strict
python - <<'PYTHON'
import hashlib, json, pathlib, os
root = pathlib.Path('site')
page = (root/'index.html').read_bytes()
title = pathlib.Path('docs/index.md').read_text().splitlines()[0].removeprefix('# ')
assert title and title.encode() in page
stats = os.statvfs('/tmp')
print(json.dumps(dict(page=hashlib.sha256(page).hexdigest(),
    site=sum(p.stat().st_size for p in root.rglob('*') if p.is_file()),
    scratch=(stats.f_blocks-stats.f_bfree)*stats.f_frsize,
    memory_peak=int(pathlib.Path('/sys/fs/cgroup/memory.peak').read_text()))))
PYTHON
sleep 1'''


def concurrent(peer, environment, command):
    start = time.monotonic()
    pending = {peer.call('execute', environment=environment, command=command, seconds=90)['job']
               for _ in range(2)}
    results = []
    while pending:
        check(time.monotonic() - start < 110, 'Missing concurrent job')
        if not (event := peer.controller.claim(peer.lease)):
            time.sleep(0.05)
            continue
        keys = [key for key in pending if key in event.text]
        check(event.kind == 'job' and keys, 'Unexpected concurrent event')
        peer.controller.acknowledge(peer.lease, event)
        for key in keys:
            pending.remove(key)
            result = peer.call('job', job=key)
            check(result['state'] == 'finished' and result['exit_code'] == 0
                  and not result['truncated'], f"Concurrent job failed: {result.get('error')}")
            results.append(result)
    print('pair wall seconds', round(time.monotonic() - start, 3))
    return results


def validate(batch, output):
    """Only accept a one-to-one match to the operator's pinned wheel set."""
    rows = [json.loads(line) for line in output.splitlines()]
    expected = {name: (size, sha) for _, name, size, sha in batch}
    check(len(rows) == len(batch), "Wrong wheel count")
    urls = {}
    for name, size, sha, url in rows:
        check(
            name not in urls
            and expected.get(name) == (size, sha)
            and re.fullmatch(
                r"https://files\.pythonhosted\.org/packages/[0-9a-f]{2}/[0-9a-f]{2}/[0-9a-f]{60}/"
                + re.escape(name),
                url,
            ),
            "Unexpected PyPI wheel",
        )
        urls[name] = url
    return urls


class Peer:
    """One sequential scripted peer, exercising authorization and durable jobs."""

    def __init__(self, task):
        self.controller = c = Controller()
        profile = Profile(os.environ["SMAT_IMAGE_ID"], "scripted")
        self.run = c.create(
            "Offline tooling control", task.revision, profile.name, profile.provider, task=task, seconds=180
        )
        lease = c.launch(self.run)
        task.checkout(lease.member)
        c.ready(lease, "process-" + uuid4().hex, str(uuid4()))
        c.acknowledge(lease, c.claim(lease))
        self.lease = lease

    def call(self, name, **args):
        reply = self.controller.tool(self.run, self.lease.token, name, uuid4().hex, args)
        check("result" in reply, f"{name} rejected: {reply.get('error')}")
        return reply["result"]

    def job(self, name, **args):
        key = self.call(name, **args)["job"]
        deadline = time.monotonic() + 100
        while not (event := self.controller.claim(self.lease)):
            check(time.monotonic() < deadline, "Missing job notification")
            time.sleep(0.05)
        check(event.kind == "job" and key in event.text, "Unexpected event")
        self.controller.acknowledge(self.lease, event)
        result = self.call("job", job=key)
        if name != "install":
            check(
                result["state"] == "finished"
                and not result.get("exit_code")
                and not result.get("truncated"),
                f"{name} failed: {result.get('error')}",
            )
        return result

    def stop(self):
        self.controller.stop(self.run)
        self.controller.stopped(self.run)
        record = self.controller.export(self.run)
        receipts = record["task"]["workbench"]["jobs"]
        print("jobs", len(receipts), "reserved", sum(j.get("reserved_bytes", 0) for j in receipts))
        return record


def acquire(peer):
    metadata, wheels = [], {}
    for start in range(0, len(PINS), 8):
        batch = PINS[start:start + 8]
        files = {}
        for spec, name, _, _ in batch:
            url = "https://pypi.org/pypi/" + spec.replace("==", "/") + "/json"
            row = peer.job("acquire", url=url, metadata=True)
            files[name + ".json"] = row["job_id"]
            metadata.append(row)
        result = peer.job("inspect_metadata", files=files, command=INSPECT)
        urls = validate(batch, result["output"])
        print("inspection", result["elapsed_ms"], "ms", len(result["output"].encode()), "bytes")
        for spec, name, size, sha in batch:
            row = peer.job("acquire", url=urls[name], max_bytes=size, sha256=sha)
            check((row["size"], row["sha256"]) == (size, sha), "Bad transfer")
            wheels[name] = row["job_id"]
            print("cached", spec, size)
    print("metadata bytes", sum(r["size"] for r in metadata))
    return wheels


def check_install(result, cached, objects, expect_limit):
    print("installation", result["state"], result.get("elapsed_ms"), result.get("error"))
    check(result.get("exit_code") == 0 and not result["truncated"], "Offline pip failed")
    metrics = json.loads(result["output"].splitlines()[-1])
    print(metrics)
    check(metrics["versions"] == dict(p[0].split("==") for p in PINS), "Resolution mismatch")
    check(0 < metrics["files"] <= prefix.MAX_FILES, "File count out of bounds")
    encoded = (
        metrics["payload"]
        + metrics["paths"]
        + len(prefix.MAGIC)
        + (1 + metrics["files"]) * prefix.HEADER.size
    )
    if not expect_limit:
        check(result.get("size") == encoded, "Unexpected retained size")
    print("projected prefix bytes", encoded, "cached bytes", sum(cached.values()))
    if expect_limit:
        check(
            metrics["payload"] > prefix.MAX_BYTES
            and result["state"] == "failed"
            and "oversized" in result.get("error", "")
            and "environment" not in result
            and "sha256" not in result,
            "Expected an oversized prefix, not a successful install or another failure",
        )
        check(snapshot(objects) == cached, "Failed install changed cache")
    else:
        check(
            result["state"] == "finished" and result["environment"] == result["job_id"],
            "Prefix could not be retained",
        )


def snapshot(objects):
    sizes = {}
    for path in objects.path.iterdir():
        with objects.verified(path.name) as (_, size):
            sizes[path.name] = size
    return sizes


def run(task, objects, expect_limit):
    peer = Peer(task)
    try:
        baseline = peer.job("execute", command=BASELINE)
        check(baseline["output"].strip() == "missing" and baseline["tree_id"] == TREE, "Baseline")
        print("baseline verified", TREE)
        start = time.monotonic()
        wheels = acquire(peer)
        print("acquisition seconds", round(time.monotonic() - start, 2))
    finally:
        record = peer.stop()
    cached = snapshot(objects)
    check(len(cached) == 2 * len(PINS), "Expected exactly one object per download")
    check(all(cached.get(sha) == size for _, _, size, sha in PINS), "Missing pinned wheel")
    offline = Task.reopen(
        WORK,
        HOME,
        record,
        continuing=True,
        access="review",
        runner=task.runner,
        tooling=Tooling(install=True, reuse=True),
        acquisition=Acquisition(tooling=Origins(policy="offline")),
    )
    peer = Peer(offline)
    try:
        result = peer.job("install", command=INSTALL, files=wheels)
        check_install(result, cached, objects, expect_limit)
        if expect_limit:
            page = peer.call("inventory")
            check(
                page["next_offset"] is None
                and {r["job_id"] for r in page["receipts"]} == set(wheels.values()),
                "Expected only the original wheels after rejection",
            )
            print("BLOCKED: prefix size; only pinned wheel receipts are selectable")
        else:
            retained = snapshot(objects)
            check(retained == cached | {result['sha256']: result['size']}, 'Unexpected cache')
            print('retained', sum(retained.values()), 'prefix', result['sha256'])
            for digest in cached:
                objects.remove(digest)
            pages = set()
            for render in concurrent(peer, result['environment'], RENDER):
                check('mkdocs, version 1.6.1 ' in render['output'], 'Wrong MkDocs version')
                metrics = json.loads(render['output'].splitlines()[-1])
                pages.add(metrics['page'])
                print('render', render['elapsed_ms'], metrics)
            check(len(pages) == 1, 'Rendered pages differ')
            print('PASS: offline render pair; controller peak KiB',
                  resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    finally:
        peer.stop()


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--allow-pypi", action="store_true", required=True)
    cli.add_argument("--expect-prefix-limit", action="store_true")
    args = cli.parse_args()
    check(os.statvfs(WORK).f_flag & os.ST_RDONLY, "Mount the private checkout read-only")
    check(
        git(WORK, "rev-parse", "HEAD") == HANDOFF
        and not git(WORK, "status", "--porcelain")
        and not git(WORK, "remote"),
        "Expected unchanged v2 handoff without remotes",
    )
    task = Task.new(
        WORK,
        HOME,
        access="review",
        runner=jobs.identify(),
        acquisition=Acquisition(
            tooling=Origins(policy="custom", allow=["pypi.org", "files.pythonhosted.org"])
        ),
        tooling=Tooling(acquire=True),
    )
    check(task.initial_tree == TREE, "Unexpected imported tree")
    objects = tooling.store(task)
    check(not list(objects.path.iterdir()), "Expected cold cache")
    try:
        run(task, objects, args.expect_prefix_limit)
    finally:
        for path in objects.path.iterdir():
            objects.remove(path.name)
        check(not list(objects.path.iterdir()), "Cleanup failed")
        print("cache cleared")


if __name__ == "__main__":
    main()
