"""Keep the CI tool installer on the fixed uv release."""

from __future__ import annotations

import tomllib
import unittest
from pathlib import Path


class UVPinTests(unittest.TestCase):
    """Require the manifest and lock to retain the uv security fix."""

    def test_manifest_requires_fixed_uv(self) -> None:
        """Reject a lint group that restores the vulnerable installer."""
        root = Path(__file__).resolve().parents[1]
        manifest = tomllib.loads((root / "pyproject.toml").read_text())
        self.assertIn("uv==0.13.4", manifest["dependency-groups"]["lint"])

    def test_lock_resolves_fixed_uv(self) -> None:
        """Reject a stale lock even when the manifest has been corrected."""
        root = Path(__file__).resolve().parents[1]
        lock = tomllib.loads((root / "uv.lock").read_text())
        versions = {package["version"] for package in lock["package"] if package["name"] == "uv"}
        self.assertEqual(versions, {"0.13.4"})
