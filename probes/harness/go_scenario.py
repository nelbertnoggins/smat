"""Opt-in pinned Go SDK and offline test control. No credentials or inference."""

import argparse
import json
import resource
import time

from probes.copilot.probe import check
from smat import jobs, tooling
from smat.acquisition import Acquisition, Origins, Tooling
from smat.process_runtime import HOME
from smat.workspaces import Task

from .mkdocs_scenario import Peer, concurrent, snapshot
from .pyyaml_scenario import OFFLINE, WORK

# Operator pin from https://go.dev/dl/?mode=json; no redirects in the worker path.
VERSION = 'go1.27.5'
NAME = VERSION + '.linux-arm64.tar.gz'
SIZE = 67208130
SHA = '6646f0fca41f88090aef3ebbfc2b93a80b33c329f16f8a140302809eea0ebbdb'
BASELINE = OFFLINE + '''test "$(uname -m)" = aarch64
if command -v go; then exit 1; fi
echo missing'''
MEASURE = '''python -I - <<'PYTHON'
import json, os, pathlib
s = os.statvfs('/tmp')
print(json.dumps(dict(scratch=(s.f_blocks-s.f_bfree)*s.f_frsize,
    memory_peak=int(pathlib.Path('/sys/fs/cgroup/memory.peak').read_text()))))
PYTHON'''
INSTALL = OFFLINE + '''test ! -e /tmp/task
python -I - <<'PYTHON'
import json, pathlib, tarfile
root = pathlib.Path('/tmp/unpack')
root.mkdir()
count = total = 0
with tarfile.open('sdk.tar.gz', 'r|gz') as archive:
    for m in archive:
        if m.isdir() and (m.name == 'go' or m.name.startswith('go/')):
            continue
        assert m.name.startswith('go/') and m.isfile(), (m.name, m.type)
        count += 1
        total += m.size
        assert count <= 32768 and total <= 320 * 1024**2
        archive.extract(m, root, filter='data')
(root/'go').rename('/tmp/smat-tools')
print(json.dumps(dict(files=count, payload=total)))
PYTHON
''' + MEASURE
TEST = OFFLINE + '''test ! -e /tmp/inputs
export CGO_ENABLED=0 GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local GOCACHE=/tmp/cache GOMAXPROCS=1
go version
printf 'module example.invalid/answer\\ngo 1.26\\n' > go.mod
printf 'package answer\\nfunc Double(n int) int { return n+n }\\n' > answer.go
cat > answer_test.go <<'GO'
package answer
import "testing"
func TestDouble(t *testing.T) {
    if Double(21) != 42 { t.Fatal("wrong answer") }
}
GO
go test -v -count=1 ./...
''' + MEASURE


def run(task, objects):
    peer = Peer(task)
    try:
        baseline = peer.job('execute', command=BASELINE)
        check(baseline['output'].strip() == 'missing', 'Expected missing compiler')
        start = time.monotonic()
        sdk = peer.job('acquire', url='https://dl.google.com/go/' + NAME,
                       max_bytes=SIZE, sha256=SHA)
        check(sdk['stored'] and sdk['size'] == SIZE and sdk['sha256'] == SHA, 'Bad SDK')
        print('cold SDK', SIZE, 'seconds', round(time.monotonic() - start, 3))
    finally:
        record = peer.stop()

    def offline(record, **grants):
        return Peer(Task.reopen(
            WORK, HOME, record, continuing=True, access='review', runner=task.runner,
            tooling=Tooling(**grants), acquisition=Acquisition(tooling=Origins(policy='offline')),
        ))

    peer = offline(record, install=True, reuse=True)
    try:
        start = time.monotonic()
        result = peer.job('install', files={'sdk.tar.gz': sdk['job_id']}, command=INSTALL)
        print('install', result['state'], result.get('error'), result.get('output'))
        check(result['state'] == 'finished' and result['exit_code'] == 0, 'Installation failed')
        print('install ms', result['elapsed_ms'], 'wall seconds', round(time.monotonic() - start, 3))
        retained = snapshot(objects)
        check(retained == {SHA: SIZE, result['sha256']: result['size']}, 'Unexpected cache')
        print('retained', sum(retained.values()), 'prefix', result['size'], result['sha256'])
        objects.remove(SHA)
    finally:
        record = peer.stop()
    peer = offline(record, reuse=True)
    try:
        for row in concurrent(peer, result['environment'], TEST):
            output = row['output']
            check('go version ' + VERSION + ' linux/arm64' in output and
                  '--- PASS: TestDouble' in output, 'Wrong compiler or tests')
            print('test ms', row['elapsed_ms'], json.loads(output.splitlines()[-1]))
        print('PASS: offline Go tests; controller peak KiB',
              resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    finally:
        peer.stop()


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument('--allow-go-sdk', action='store_true', required=True)
    cli.parse_args()
    check(not list(WORK.iterdir()), 'Use an empty disposable workspace')
    task = Task.new(
        WORK, HOME, kind='output', access='review', runner=jobs.identify(),
        acquisition=Acquisition(tooling=Origins(policy='custom', allow=['dl.google.com'])),
        tooling=Tooling(acquire=True),
    )
    objects = tooling.store(task)
    check(not list(objects.path.iterdir()), 'Expected cold cache')
    try:
        run(task, objects)
    finally:
        for path in objects.path.iterdir():
            objects.remove(path.name)
        check(not list(objects.path.iterdir()), 'Cleanup failed')
        print('cache cleared')


if __name__ == '__main__':
    main()
