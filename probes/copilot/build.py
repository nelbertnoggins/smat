"""Build a local probe image without copying repository or user files into it."""

import base64
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.request import urlopen

VERSION = "1.0.129"
# npm dist.integrity (SHA-512), for the native Copilot CLI packages.
INTEGRITY = {
    "arm64": "5kkwnnEWwznzaC6Bc/75+a9K6KQXs2bPmi30ga4cdiyp9AAinluh3ewnQLq7Qs65U1MC8Ro8HQE56+LwDMvmZA==",
    "amd64": "1LcDFLzfkcIRhGK4nyaPLaASjb28THwld+Q1ZLLihVL1ok1AjRk0y7BRzvVvaefQnd1nDTAybAuq/6/XGqw8Rw==",
}
IMAGE = f"smat-copilot-probe:{VERSION}"


def package_archive(dist, archive=None):
    arch = subprocess.check_output(
        ["docker", "version", "--format", "{{.Server.Arch}}"], text=True
    ).strip()
    if arch not in INTEGRITY:
        raise SystemExit(f"Unsupported Docker architecture: {arch}")
    package = "copilot-linux-" + {"amd64": "x64", "arm64": "arm64"}[arch]
    url = f"https://registry.npmjs.org/@github/{package}/-/{package}-{VERSION}.tgz"
    with (
        open(archive, "rb") if archive else urlopen(url, timeout=120) as src,
        dist.open("wb") as dst,
    ):
        shutil.copyfileobj(src, dst)
    with dist.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha512").digest()
    if digest != base64.b64decode(INTEGRITY[arch]):
        raise SystemExit("Copilot package integrity mismatch")


def build(archive=None):
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        dist = directory / "copilot.tgz"
        package_archive(dist, archive)
        for name in ("Dockerfile", "fixture.py"):
            shutil.copy(Path(__file__).with_name(name), directory)
        subprocess.run(
            ["docker", "build", "--network=none", "-t", IMAGE, tmp], check=True
        )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive", help="Use a local npm tarball (integrity still checked)"
    )
    build(parser.parse_args().archive)
