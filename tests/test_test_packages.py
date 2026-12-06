"""Tests for the post-build recipe tests of named packages."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

ROOT: Path = Path(__file__).parent.parent
SCRIPT_PATH: Path = ROOT / ".github" / "scripts" / "test-packages.py"
WORKFLOW_PATH: Path = ROOT / ".github" / "workflows" / "build.yml"


def load_script() -> ModuleType:
    """Import the script (its file name has dashes)."""
    spec = importlib.util.spec_from_file_location("test_packages_script", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module: ModuleType = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestPackagesTest(unittest.TestCase):
    """ci-build skips recipe tests; the named packages (canonical viewer, bun-canary) run theirs before upload."""

    def test_selects_only_the_named_packages(self) -> None:
        """A name matches its own packages, not a longer name that ends with it."""
        with tempfile.TemporaryDirectory() as scratch:
            output = Path(scratch)
            files: list[str] = [
                "linux-64/rerun-canonical-0.44.0-canonical_3931c85_4.conda",
                "noarch/gradio-rerun-canonical-0.44.0-canonical_3931c85_3.conda",
                "noarch/gradio-rerun-0.44.0-pyh_0.conda",
                "linux-64/rerun-sdk-0.44.0-py_0.conda",
            ]
            for name in files:
                (output / name).parent.mkdir(parents=True, exist_ok=True)
                (output / name).touch()
            selected: list[Path] = load_script().built_packages(output, ["rerun-canonical", "gradio-rerun-canonical"])
            self.assertEqual([path.relative_to(output).as_posix() for path in selected], sorted(files[:2]))

    def test_build_job_runs_the_recipe_tests_after_building(self) -> None:
        """The step follows the build, in the same job, through the pixi task."""
        workflow: Any = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
        names: list[str] = [step.get("name", "") for step in workflow["jobs"]["build"]["steps"]]
        test_step: dict[str, Any] = workflow["jobs"]["build"]["steps"][names.index("Run the recipe tests of the built packages")]
        self.assertGreater(names.index("Run the recipe tests of the built packages"), names.index("Build packages"))
        self.assertEqual(test_step["run"], "pixi run test-built-packages")


if __name__ == "__main__":
    unittest.main()
