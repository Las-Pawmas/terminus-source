"""Exercise the private deployment decision with synthetic Trivy results."""
from datetime import date
import hashlib
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

import risk

summarize = runpy.run_path(str(Path(__file__).with_name("scan-summary.py")))["summarize"]


class RiskTest(unittest.TestCase):
    def setUp(self):
        self.identity = dict(revision="a" * 40, image_id="sha256:" + "b" * 64,
                             archive_sha256="d" * 64, platform="linux/arm64")
        env = patch.dict(os.environ, GITHUB_REPOSITORY=risk.REPOSITORY,
                         GITHUB_SHA=self.identity["revision"], TERMINUS_EXPOSURE="private")
        env.start()
        self.addCleanup(env.stop)
        self.finding = dict(VulnerabilityID="CVE-2026-6653", PkgName="libxml2", Status="affected",
                            InstalledVersion=risk.LIBXML_VERSION, Severity="CRITICAL")
        self.target = {"Class": "os-pkgs", "Type": "debian", "Vulnerabilities": [self.finding]}
        self.config = {"Labels": {"io.las-pawmas.imagemagick-policy-sha256": risk.POLICY},
                       "Env": ["MAGICK_CONFIGURE_PATH=/etc/terminus/imagemagick"]}
        self.image = dict(architecture="arm64", os="linux", config=self.config)
        self.report = dict(SchemaVersion=2, ArtifactType="container_image",
                           Metadata=dict(ImageID=self.identity["image_id"], ImageConfig=self.image),
                           Results=[self.target, {"Type": "gemspec"}, {"Type": "node-pkg"}])

    def scan(self, day=date(2027, 1, 1)):
        return summarize(self.report, day, self.identity)[1]

    def test_window_does_not_roll(self):
        self.assertEqual(self.scan(date(2026, 12, 30)), 1)
        self.assertEqual(self.scan(date(2026, 12, 31)), 0)
        self.assertEqual(self.scan(date(2027, 1, 29)), 0)
        self.assertEqual(self.scan(date(2027, 1, 30)), 1)

    def test_multiple_verified_builds(self):
        for digit in "12":
            os.environ["GITHUB_SHA"] = digit * 40
            self.identity.update(revision=digit * 40, image_id="sha256:" + digit * 64,
                                 archive_sha256=digit * 64)
            self.report["Metadata"]["ImageID"] = self.identity["image_id"]
            summary, blocked = summarize(self.report, risk.START, self.identity)
            self.assertEqual(blocked, 0)
            self.assertIn("CVE-2026-6653 accepted", summary)
            self.assertIn("2027-01-30", summary)

    def test_scope(self):
        for obj, key in [(os.environ, "TERMINUS_EXPOSURE"), (os.environ, "GITHUB_REPOSITORY"),
                         (os.environ, "GITHUB_SHA"), (self.image, "architecture"), (self.image, "os"),
                         (self.identity, "archive_sha256"), (self.identity, "platform"),
                         (self.target, "Type")]:
            with self.subTest(key=key), patch.dict(obj, {key: "public"}):
                self.assertEqual(self.scan(), 1)
        del os.environ["TERMINUS_EXPOSURE"]
        self.assertEqual(self.scan(), 1)

    def test_requires_verified_identity(self):
        self.assertEqual(summarize(self.report, risk.START)[1], 1)
        self.identity["image_id"] = "sha256:" + "9" * 64
        with self.assertRaises(ValueError):
            self.scan()

    def test_restrictions_required(self):
        policy = Path(__file__).resolve().parents[2] / "config/imagemagick/policy.xml"
        self.assertEqual(hashlib.sha256(policy.read_bytes()).hexdigest(), risk.POLICY)
        for change in [dict(Labels={}), dict(Env=[]), dict(Env=["MAGICK_CONFIGURE_PATH=/tmp"])]:
            with patch.dict(self.config, change):
                self.assertEqual(self.scan(), 1)

    def test_fix_or_other_finding(self):
        for field in ("PkgName", "InstalledVersion", "Status", "FixedVersion", "VulnerabilityID"):
            with self.subTest(field=field), patch.dict(self.finding, {field: "different"}):
                self.assertEqual(self.scan(), 1)

    def test_additional_blockers(self):
        for change in [{}, dict(VulnerabilityID="other"), dict(Severity="HIGH", FixedVersion="2")]:
            with patch.dict(self.target, Vulnerabilities=[self.finding, dict(self.finding, **change)]):
                self.assertEqual(self.scan(), 2)


if __name__ == "__main__":
    unittest.main()
