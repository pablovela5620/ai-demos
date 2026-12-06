"""Contract tests for the bun-canary package recipe."""

from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path
from typing import Any

import yaml

ROOT: Path = Path(__file__).parent.parent
RECIPE_DIR: Path = ROOT / "recipes" / "bun-canary"


def load_recipe() -> dict[str, Any]:
    """The recipe as YAML; the `${{ }}` expressions stay strings."""
    return yaml.safe_load((RECIPE_DIR / "recipe.yaml").read_text(encoding="utf-8"))


class BunCanaryRecipeTest(unittest.TestCase):
    """bun-canary repacks one immutable npm canary of Bun next to conda-forge bun."""

    def test_sources_are_pinned_npm_tarballs_per_platform(self) -> None:
        """Each platform takes the @oven/bun-<os>-<arch> tarball of the pinned canary, with a sha256."""
        recipe: dict[str, Any] = load_recipe()
        npm_version: str = recipe["context"]["npm_version"]
        self.assertRegex(npm_version, r"^\d+\.\d+\.\d+-canary\.\d{8}\.\d+$")
        sources: dict[str, dict[str, str]] = {
            re.fullmatch(r'target_platform == "([\w-]+)"', item["if"]).group(1): item["then"]
            for item in recipe["source"]
        }
        npm_names: dict[str, str] = {
            "linux-64": "bun-linux-x64",
            "linux-aarch64": "bun-linux-aarch64",
            "osx-arm64": "bun-darwin-aarch64",
        }
        self.assertEqual(sorted(sources), sorted(npm_names))
        for platform, npm_name in npm_names.items():
            self.assertEqual(
                sources[platform]["url"],
                f"https://registry.npmjs.org/@oven/{npm_name}/-/{npm_name}-${{{{ npm_version }}}}.tgz",
            )
            self.assertRegex(sources[platform]["sha256"], r"^[0-9a-f]{64}$")

    def test_installs_bun_canary_and_not_bun(self) -> None:
        """Only bin/bun-canary: a bin/bun would clobber conda-forge bun in the same environment."""
        recipe: dict[str, Any] = load_recipe()
        build_script: str = (RECIPE_DIR / "build.sh").read_text(encoding="utf-8")
        self.assertEqual(recipe["package"]["name"], "bun-canary")
        self.assertIn('"${PREFIX}/bin/bun-canary"', build_script)
        self.assertNotIn('"${PREFIX}/bin/bun"', build_script)
        self.assertIn({"package_contents": {"bin": ["bun-canary"]}}, recipe["tests"])

    def test_ci_runs_the_recipe_tests(self) -> None:
        """ci-build passes --no-test, so the post-build test task must name bun-canary."""
        tasks: dict[str, Any] = tomllib.loads((ROOT / "pixi.toml").read_text(encoding="utf-8"))["tasks"]
        self.assertIn(" bun-canary", tasks["test-built-packages"])


if __name__ == "__main__":
    unittest.main()
