"""Tests for the canonical viewer's recipes: one release, tested and publishable as a whole."""

from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path
from typing import Any

import yaml

ROOT: Path = Path(__file__).parent.parent
RECIPES: Path = ROOT / "recipes"
PACKAGES: tuple[str, ...] = ("rerun-canonical", "gradio-rerun-canonical", "rerun-web-viewer-canonical")


def load_recipe(name: str) -> dict[str, Any]:
    """The parsed ``recipes/<name>/recipe.yaml``."""
    return yaml.safe_load((RECIPES / name / "recipe.yaml").read_text(encoding="utf-8"))


class CanonicalRecipesTest(unittest.TestCase):
    """Every canonical surface runs one build of the viewer."""

    def test_recipes_build_one_monorepo_commit(self) -> None:
        """Both recipes name the same Rerun version, monorepo commit and archive hash."""
        native: dict[str, Any] = load_recipe("rerun-canonical")
        web: dict[str, Any] = load_recipe("gradio-rerun-canonical")
        for key in ("version", "commit"):
            self.assertEqual(native["context"][key], web["context"][key])
        self.assertEqual(native["source"][0]["sha256"], web["source"][0]["sha256"])

    def test_web_packages_share_one_staged_build(self) -> None:
        """The gradio package and the npm module take their files from the same web build, under one build string."""
        outputs: list[dict[str, Any]] = load_recipe("gradio-rerun-canonical")["outputs"]
        staged: list[str] = [output["staging"]["name"] for output in outputs if "staging" in output]
        packages: dict[str, dict[str, Any]] = {output["package"]["name"]: output for output in outputs if "package" in output}
        self.assertEqual(len(staged), 1)
        self.assertEqual(set(packages), {"gradio-rerun-canonical", "rerun-web-viewer-canonical"})
        self.assertEqual({output["inherit"]["from"] for output in packages.values()}, set(staged))
        # An output that inherits a staging build does not get a top-level number or string.
        self.assertEqual({output["build"]["number"] for output in packages.values()}, {"${{ build_number }}"})
        self.assertEqual({output["build"]["string"] for output in packages.values()}, {"canonical_${{ commit[:7] }}_${{ build_number }}"})

    def test_only_the_staging_output_has_a_build_script(self) -> None:
        """A file named build.sh would run again for each package output, on the already built tree."""
        self.assertFalse((RECIPES / "gradio-rerun-canonical" / "build.sh").exists())

    def test_build_tasks_allow_staging_outputs(self) -> None:
        """rattler-build refuses the web recipe without ``--experimental``."""
        tasks: dict[str, Any] = tomllib.loads((ROOT / "pixi.toml").read_text(encoding="utf-8"))["tasks"]
        for name in ("build-new", "build-all", "ci-build"):
            self.assertIn("--experimental", tasks[name].split(), name)

    def test_ci_tests_every_package_before_upload(self) -> None:
        """ci-build skips recipe tests, so each package is named in ``test-built-packages``."""
        tasks: dict[str, Any] = tomllib.loads((ROOT / "pixi.toml").read_text(encoding="utf-8"))["tasks"]
        self.assertLessEqual(set(PACKAGES), set(tasks["test-built-packages"].split()))

    def test_staging_publisher_accepts_every_package(self) -> None:
        """The prebuilt-package job lists each package and finds the recipe that holds its version."""
        workflow: str = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
        allowlist: re.Match[str] | None = re.search(r"for package in ([^;]+); do", workflow)
        assert allowlist is not None
        self.assertLessEqual(set(PACKAGES), set(allowlist.group(1).split()))
        # The npm module has no recipe directory of its own.
        self.assertIn('[[ "$package" == rerun-web-viewer-canonical ]] && recipe=gradio-rerun-canonical', workflow)


if __name__ == "__main__":
    unittest.main()
