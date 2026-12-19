"""Keep the CI tool installer on the fixed uv release."""

from __future__ import annotations

import shlex
import tomllib
import unittest
from pathlib import Path

import yaml


class UVPinTests(unittest.TestCase):
    """Require the manifest and lock to retain the uv security fix."""

    def test_manifest_requires_fixed_uv(self) -> None:
        """Reject a lint group that restores the vulnerable installer."""
        root = Path(__file__).resolve().parents[1]
        manifest = tomllib.loads((root / "pyproject.toml").read_text())
        self.assertIn("uv==0.13.16", manifest["dependency-groups"]["lint"])

    def test_lock_resolves_fixed_uv(self) -> None:
        """Reject a stale lock even when the manifest has been corrected."""
        root = Path(__file__).resolve().parents[1]
        lock = tomllib.loads((root / "uv.lock").read_text())
        versions = {package["version"] for package in lock["package"] if package["name"] == "uv"}
        self.assertEqual(versions, {"0.13.16"})

    def test_guardrail_uses_trusted_pytest(self) -> None:
        """Retain the parent's pytest fix without restoring target-owned tooling."""
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.safe_load((root / ".github/workflows/ci.yaml").read_text())
        steps = workflow["jobs"]["guardrail-test"]["steps"]
        manifests = [
            step for step in steps if step.get("with", {}).get("path") == "trusted-tooling"
        ]
        self.assertEqual(len(manifests), 1)
        self.assertEqual(manifests[0]["with"]["repository"], "${{ github.repository }}")
        self.assertEqual(manifests[0]["with"]["ref"], "${{ github.workflow_sha }}")
        installers = [
            step for step in steps if step.get("uses", "").startswith("astral-sh/setup-uv@")
        ]
        self.assertEqual(len(installers), 1)
        self.assertEqual(installers[0]["with"]["version-file"], "trusted-tooling/pyproject.toml")
        runs = [step["run"] for step in steps if "run" in step]
        self.assertEqual(len(runs), 1)
        self.assertEqual(
            shlex.split(runs[0]),
            [
                "uv",
                "run",
                "--project",
                "$GITHUB_WORKSPACE/trusted-tooling",
                "--locked",
                "--no-build",
                "--group",
                "test",
                "pytest",
                "tests/",
                "-v",
            ],
        )
