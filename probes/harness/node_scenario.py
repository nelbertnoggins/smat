"""Opt-in Node and npm control. Real public reads, scripted choices, no inference."""

import argparse
import json

from probes.copilot.probe import check
from smat import jobs, tooling
from smat.acquisition import Tooling
from smat.process_runtime import HOME
from smat.workspaces import Task

from .mkdocs_scenario import Peer
from .pyyaml_scenario import OFFLINE, WORK

# Operator pin: https://nodejs.org/dist/v24.19.0/SHASUMS256.txt
NODE = 'https://nodejs.org/dist/v24.19.0/node-v24.19.0-linux-arm64.tar.xz'
SHA = '01443c1e1a29e531ccad5a46fefa6df490d2189c49f7955904aecdbb0fe86fdc'
REGISTRY = 'https://registry.npmjs.org/playwright-core'
TARBALL = REGISTRY + '/-/playwright-core-1.49.1.tgz'
PIN = 'sha512-BzmpVcs4kE2CH15rWfzpjzVGhWERJfmnXmniSyKeRZUs9Ws65m+RGIi7mjJK/euCegfn3i7jvqWeWyHe9y3Vgg=='
INSPECT = OFFLINE + '''python -I - <<'PY'
import json
with open('registry.json') as f:
    d = json.load(f)['dist']
print(json.dumps([d['tarball'], d['integrity']]))
PY'''
# Select ordinary files only. Call npm's real entry point rather than retaining links.
INSTALL = OFFLINE + '''python -I - <<'PY'
from pathlib import Path
import tarfile
root = Path('/tmp/smat-tools')
with tarfile.open('node.tar.xz', 'r|xz') as archive:
    for entry in archive:
        assert entry.name.startswith('node-v24.19.0-linux-arm64/') or entry.isdir()
        if not entry.isfile():
            continue
        entry.name = entry.name.split('/', 1)[1]
        if entry.name == 'bin/node' or entry.name.startswith('lib/node_modules/npm/'):
            archive.extract(entry, root, filter='data')
PY
export PATH=/tmp/smat-tools/bin:$PATH
cd /tmp/smat-tools
node -v
node lib/node_modules/npm/bin/npm-cli.js --version
node lib/node_modules/npm/bin/npm-cli.js install --offline --no-audit --no-fund --ignore-scripts --no-bin-links --no-save /tmp/inputs/pw.tgz
'''
TEST = OFFLINE + '''test ! -e /tmp/inputs
node --version
node /tmp/smat-tools/lib/node_modules/npm/bin/npm-cli.js --version
node /tmp/smat-tools/node_modules/playwright-core/cli.js --version
'''


def run(task, objects):
    peer = Peer(task)
    try:
        peer.job('execute', command=OFFLINE + 'if command -v node || command -v npm; then exit 1; fi')
        sdk = peer.job('acquire', url=NODE, sha256=SHA, max_bytes=30553480)
        metadata = peer.job('acquire', url=REGISTRY + '/1.49.1', metadata=True)
        selection = peer.job('inspect_metadata', files={'registry.json': metadata['job_id']},
                             command=INSPECT)
        check(json.loads(selection['output']) == [TARBALL, PIN], 'Registry mismatch')
        pkg = peer.job('acquire', url=TARBALL, integrity=PIN, max_bytes=5 * tooling.MIB)
        hit = peer.job('acquire', url=TARBALL, integrity=PIN, max_bytes=5 * tooling.MIB)
        check(hit.get('cached_from') == pkg['job_id'], 'Missing cache hit')
        for item in (sdk, metadata, pkg):
            check(item['stored'], 'Expected cold acquisition')
            print(item['size'], item['sha256'])
        installed = peer.job('install', files={'node.tar.xz': sdk['job_id'], 'pw.tgz': pkg['job_id']},
                             command=INSTALL)
        print('install', installed.get('output'), installed.get('error'))
        check(installed.get('exit_code') == 0 and 'environment' in installed, 'Offline npm failed')
        print('environment', installed['size'], installed['sha256'])
        for item in (sdk, metadata, pkg):
            objects.remove(item['sha256'])
        for _ in range(2):
            result = peer.job('execute', command=TEST, environment=installed['environment'])
            lines = result['output'].splitlines()
            check(len(lines) == 3 and lines[0] == 'v24.19.0' and lines[2] == 'Version 1.49.1',
                  'Wrong versions')
            print('PASS offline reuse:', lines)
    finally:
        peer.stop()


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument('--allow-node-npm', action='store_true', required=True)
    cli.parse_args()
    check(not list(WORK.iterdir()), 'Use an empty disposable workspace')
    task = Task.new(WORK, HOME, kind='output', access='review', runner=jobs.identify(),
                    tooling=Tooling(acquire=True, install=True, reuse=True))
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
