"""Run the recipe tests of named packages that the build wrote.

``ci-build`` passes ``--no-test``: many recipes here need a GPU or a device for their tests. The packages named on the
command line run their own recipe tests (``rattler-build test``) on the built file before anything is uploaded; the
canonical viewer's are ``rerun-canonical --version`` / ``mcp --help``, ``import gradio_rerun`` and a load of the npm
module in Node. A package that this run did not build (``--skip-existing``) is not tested.

Usage: python .github/scripts/test-packages.py OUTPUT_DIR NAME...
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


def built_packages(output_dir: Path, names: list[str]) -> list[Path]:
    """The ``.conda`` files under ``output_dir`` of the packages ``names`` (``<name>-<version>-<build>.conda``)."""
    pattern: re.Pattern[str] = re.compile(rf"(?:{'|'.join(map(re.escape, names))})-[^-]+-[^-]+\.conda")
    return sorted(path for path in output_dir.rglob("*.conda") if pattern.fullmatch(path.name))


def main(argv: list[str]) -> int:
    """Test every built package of the named ones; fail on the first failing test."""
    output_dir: Path = Path(argv[1])
    packages: list[Path] = built_packages(output_dir, argv[2:])
    if not packages:
        print(f"no {', '.join(argv[2:])} package under {output_dir}: nothing to test")
    for package in packages:
        channels: list[str] = ["-c", str(output_dir.resolve()), "-c", "https://prefix.dev/ai-demos", "-c", "conda-forge"]
        subprocess.run(["rattler-build", "test", *channels, "--package-file", str(package)], check=True)
        print(f"{package.name}: recipe tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
