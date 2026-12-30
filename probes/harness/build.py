"""Build the disposable application from an allow-listed context, not a checkout mount."""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from probes.copilot.build import VERSION, package_archive

IMAGE = f"smat-harness-probe:{VERSION}"
ROOT = Path(__file__).resolve().parents[2]


def build(archive=None):
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        shutil.copy(ROOT / "requirements.txt", directory)
        shutil.copy(Path(__file__).with_name("Dockerfile"), directory)
        for folder in (
            "smat",
            "third_party/agensh",
            "probes/copilot",
            "probes/harness",
        ):
            for path in (ROOT / folder).rglob("*"):
                if path.is_symlink() or not path.is_file():
                    continue
                if (
                    path.suffix not in {".py", ".sql", ".ts", ".mts"}
                    and path.name != "LICENSE"
                ):
                    continue
                dest = directory / path.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(path, dest)
                dest.chmod(0o644)
        shutil.copy(ROOT / "skills/smat/SKILL.md", directory / "SKILL.md")
        package_archive(directory / "copilot.tgz", archive)
        subprocess.run(["docker", "build", "-t", IMAGE, tmp], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive", help="Local Copilot npm tarball (integrity checked)"
    )
    build(parser.parse_args().archive)
