"""Keep the CI tool installer pinned to a stable, patched uv release."""

from __future__ import annotations

import re
import shlex
import tomllib
import unittest
from pathlib import Path

import yaml

# First patched release for https://github.com/advisories/GHSA-hq85-5cpj-mr62.
MINIMUM_UV = (0, 13, 4)


def pinned_uv_version(requirements: list[str]) -> str:
    """Require one unconditional exact pin to a stable uv release at or above the floor."""
    entries = [r.strip() for r in requirements if re.match(r"\s*uv\b(?![-.])", r, re.I)]
    match = (
        re.fullmatch(r"uv\s*==\s*((?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2})", entries[0], re.I)
        if len(entries) == 1
        else None
    )
    if match is None:
        raise ValueError("lint must specify exactly one unconditional stable uv==X.Y.Z pin")
    version = match[1]
    if tuple(map(int, version.split("."))) < MINIMUM_UV:
        raise ValueError(f"uv {version} is below the GHSA-hq85-5cpj-mr62 security floor")
    return version


class UVPinTests(unittest.TestCase):
    """Require the manifest and lock to retain the uv security fix."""

    def test_manifest_and_lock_agree_on_patched_uv(self) -> None:
        """Check the security floor and reject a stale or ambiguous lock."""
        root = Path(__file__).resolve().parents[1]
        manifest = tomllib.loads((root / "pyproject.toml").read_text())
        lock = tomllib.loads((root / "uv.lock").read_text())
        pin = pinned_uv_version(manifest["dependency-groups"]["lint"])
        versions = [package["version"] for package in lock["package"] if package["name"] == "uv"]
        self.assertEqual(versions, [pin])

    def test_uv_pin_policy(self) -> None:
        """Allow security fixes and later releases without accepting a weaker pin."""
        for version in ("0.13.4", "0.13.10", "0.14.0", "1.0.0"):
            with self.subTest(version=version):
                self.assertEqual(pinned_uv_version([f"uv=={version}"]), version)
        for requirements in (
            ["uv-tool==1.0.0"],
            ["uv==0.13.3"],
            ["uv>=0.13.4"],
            ["uv==0.13.*"],
            ["uv==0.14.0rc1"],
            ["uv==0.14.0; python_version >= '3.12'"],
            ["uv==0.13.4", "UV==0.14.0"],
        ):
            with self.subTest(requirements=requirements), self.assertRaises(ValueError):
                pinned_uv_version(requirements)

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
