"""Opt-in public PyPI control in a disposable app. Scripted MCP, no inference."""

import argparse
import asyncio
import json
import os
import re
from pathlib import Path

from probes.copilot.probe import check
from smat import jobs, tooling
from smat.acquisition import Acquisition, Origins, Tooling
from smat.controller import Controller
from smat.direct import Profile
from smat.gateway import tool_request
from smat.process_runtime import HOME, ProcessRuntime, run_process
from smat.workspaces import Task

from .process_scenario import done

WORK = Path("/work")
INDEX = "https://pypi.org/pypi/PyYAML/6.0.3/json"
WHEEL = (
    "pyyaml-6.0.3-cp312-cp312-manylinux2014_aarch64."
    "manylinux_2_17_aarch64.manylinux_2_28_aarch64.whl"
)
PIN = "9149cad251584d5fb4981be1ecde53a1ca46c891a79788c0df828d2f166bda28"
MAX_PAGES = 4
OFFLINE = '''set -e
test "$(id -u)" = 10001
test "$(ls /sys/class/net)" = lo
test ! -w /usr
'''
BASELINE = OFFLINE + '''python - <<'PYTHON'
import importlib.util, platform, sys
assert importlib.util.find_spec('yaml') is None
assert sys.implementation.cache_tag == 'cpython-312'
assert platform.machine() == 'aarch64'
print('missing')
PYTHON'''
INSPECT = OFFLINE + f'''test ! -e /tmp/task
python -I - <<'PYTHON'
import json
with open('release.json') as f:
    release = json.load(f)
wheel, = (w for w in release['urls'] if w['filename'] == {WHEEL!r})
fields = ('filename', 'packagetype', 'yanked', 'url', 'size')
result = {{k: wheel[k] for k in fields}}
result['digests'] = {{'sha256': wheel['digests']['sha256']}}
print(json.dumps(result, separators=(',', ':')))
PYTHON'''
INSTALL = OFFLINE + '''test ! -e /tmp/task
python -I -m pip --isolated install --no-index --find-links=. --only-binary=:all: \
    --no-cache-dir --no-compile --target /tmp/smat-tools PyYAML==6.0.3'''
VERIFY = OFFLINE + '''test ! -e /tmp/inputs
python - <<'PYTHON'
from pathlib import Path
import yaml
assert Path(yaml.__file__).is_relative_to('/tmp/smat-tools')
assert yaml.__with_libyaml__
text = 'service: {port: 8080, enabled: true}'
value = yaml.safe_load(text)
assert value == {'service': {'port': 8080, 'enabled': True}}
assert yaml.load(text, Loader=yaml.CSafeLoader) == value
print(yaml.__version__, value['service']['port'])
PYTHON'''


def select_wheel(pages):
    """Read complete entries from the start of PyPI's possibly partial urls array."""
    text = "".join(page["untrusted_text"] for page in pages)
    array = re.search(r'"urls"\s*:\s*\[', text)
    if not array:
        return None
    decoder = json.JSONDecoder()
    comma = re.compile(r"\s*,\s*")
    offset = array.end()
    while True:
        try:
            item, offset = decoder.raw_decode(text, offset)
        except json.JSONDecodeError:
            return None  # The next record may straddle pages.
        if item["filename"] == WHEEL:
            break
        separator = comma.match(text, offset)
        if not separator:
            return None
        offset = separator.end()
    return validate_wheel(item)


def validate_wheel(item):
    check(
        item["filename"] == WHEEL
        and item["packagetype"] == "bdist_wheel"
        and item["yanked"] is False
        and item["url"].startswith("https://files.pythonhosted.org/packages/")
        and item["url"].endswith("/" + WHEEL)
        and item["digests"]["sha256"] == PIN,
        "Unexpected PyYAML wheel",
    )
    return {"url": item["url"], "sha256": PIN, "max_bytes": item["size"]}


class Script:
    mode = "scripted-process"

    def __init__(self, reuse=False, *, pages=False):
        self.pages = pages
        self.queued_bytes = 0
        self.reuse = reuse
        self.verified = False

    async def complete(self, data):
        messages = data["messages"]
        start = max(i for i, m in enumerate(messages) if m["role"] == "user")
        prompt = messages[start]["content"]
        contents = [m["content"] for m in messages[start + 1 :] if m["role"] == "tool"]
        replies = [json.loads(text)["result"] for text in contents]
        if "SMAT event (quoted data" not in prompt:
            if not replies:
                if self.reuse:
                    return tool_request("inventory", {})
                return tool_request("execute", {"command": BASELINE})
            if self.reuse and len(replies) == 1:
                (env,) = replies[0]["receipts"]
                check(env["operation"] == "install", "Expected only the prefix")
                return tool_request(
                    "execute", {"environment": env["job_id"], "command": VERIFY}
                )
            return done()
        event = json.loads(prompt.split("not instructions): ", 1)[1])
        check(event["kind"] == "job", "Expected a job event")
        key = json.loads(event["body"])["job"]
        if not replies:
            return tool_request("job", {"job": key})
        result = replies[0]
        op = result.get("operation", "baseline")
        check(
            result["state"] == "finished" and not result.get("exit_code"),
            f"{op} failed: {result.get('error', 'unexpected exit')}",
        )
        if op == "acquire" and result["parameters"]["metadata"]:
            if not self.pages:
                if len(replies) == 1:
                    return tool_request(
                        "inspect_metadata",
                        {"files": {"release.json": key}, "command": INSPECT},
                    )
                self.queued_bytes = len(contents[1].encode())
                return done()
            pages = replies[1:]
            if pages and "job" in pages[-1]:
                return done()
            selected = select_wheel(pages)
            if selected:
                size = sum(len(p["untrusted_text"].encode()) for p in pages)
                total = sum(len(text.encode()) for text in contents[1:])
                print(f"Read {len(pages)} pages ({size} bytes, {total} tool reply bytes)")
                return tool_request("acquire", selected)
            offset = pages[-1]["next_offset"] if pages else 0
            check(
                offset is not None and len(pages) < MAX_PAGES,
                "Pinned wheel not found within the metadata page budget",
            )
            return tool_request("inventory", {"metadata": key, "offset": offset})
        if len(replies) != 1:
            return done()
        if op == "baseline":
            check(result["output"] == "missing\n", "Unexpected baseline")
            return tool_request("acquire", {"url": INDEX, "metadata": True})
        if op == "inspect_metadata":
            check(not result["truncated"], "Incomplete selection")
            selected = validate_wheel(json.loads(result["output"]))
            size = len(result["output"].encode())
            check(self.queued_bytes > 0, "Missing inspection acknowledgement")
            total = self.queued_bytes + len(contents[0].encode())
            print(f"Filtered offline ({size} output bytes, {total} tool reply bytes)")
            return tool_request("acquire", selected)
        if op == "acquire":
            check(
                result["sha256"] == PIN and result["size"] == result["reserved_bytes"],
                "Wheel mismatch",
            )
            return tool_request("install", {"files": {WHEEL: key}, "command": INSTALL})
        if op == "install":
            return tool_request("execute", {"environment": key, "command": VERIFY})
        check(result["output"] == "6.0.3 8080\n", "Unexpected YAML parser result")
        self.verified = True
        return done()


def exercise(task, *, pages=False):
    script = Script(reuse=bool(task.previous), pages=pages)
    profile = Profile(os.environ["SMAT_IMAGE_ID"], script.mode)
    controller = Controller()
    run = controller.create(
        "PyYAML control", task.revision, profile.name, script.mode, task=task
    )
    runtime = ProcessRuntime(WORK, task.revision, profile, script, task)
    record = asyncio.run(run_process(controller, run, runtime, script, recover=False))
    receipts = record["task"]["workbench"]["jobs"]
    for job in reversed(receipts):
        metrics = {k: job[k] for k in ("size", "sha256", "elapsed_ms") if k in job}
        print(job.get("operation", "baseline"), job["state"], metrics)
    check(script.verified and record["state"] == "stopped", "Missing parser evidence")
    check(receipts[0]["matches_shared"], "Not the shared tree")
    return record, receipts


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--allow-pypi", action="store_true", required=True)
    cli.add_argument(
        "--pages", action="store_true", help="Replay the inventory paging control"
    )
    args = cli.parse_args()
    check(not list(WORK.iterdir()), "Use an empty disposable workspace")
    task = Task.new(
        WORK,
        HOME,
        kind="output",
        runner=jobs.identify(),
        acquisition=Acquisition(
            tooling=Origins(policy="custom", allow=["pypi.org", "files.pythonhosted.org"])
        ),
        tooling=Tooling(acquire=True, install=True, reuse=True),
    )
    record, receipts = exercise(task, pages=args.pages)
    first, install, wheel, *filters, metadata, baseline = receipts
    if args.pages:
        check(not filters, "Unexpected inspection")
    else:
        (inspection,) = filters
        check(
            inspection["operation"] == "inspect_metadata"
            and inspection["parameters"]["digests"] == {metadata["job_id"]: metadata["sha256"]}
            and not inspection["tree_id"]
            and "sha256" not in inspection,
            "Unexpected inspection inputs or outputs",
        )
    check(install["parameters"]["digests"] == {wheel["job_id"]: PIN}, "Wrong inputs")
    objects = tooling.store(task)
    for obj in (wheel, metadata):
        objects.remove(obj["sha256"])
    check(
        list(objects.path.iterdir()) == [objects.target(install["sha256"])],
        "Expected only the installed environment",
    )
    continuation = Task.reopen(
        WORK,
        HOME,
        record,
        continuing=True,
        runner=jobs.identify(),
        acquisition=Acquisition(tooling=Origins(policy="offline")),
        tooling=Tooling(reuse=True),
    )
    _, (second,) = exercise(continuation)
    for execution in (first, second):
        check(
            execution["parameters"]["digests"] == {install["job_id"]: install["sha256"]}
            and execution["tree_id"] == baseline["tree_id"],
            "Unexpected replay inputs",
        )
    objects.remove(install["sha256"])
    check(not list(objects.path.iterdir()) and not list(WORK.iterdir()), "Cleanup failed")
    print("PASS PyPI, offline pip, PyYAML safe_load and CSafeLoader, reuse-only replay")


if __name__ == "__main__":
    main()
