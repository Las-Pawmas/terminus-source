"""Exercise owner review without contacting GitHub or granting a real exception."""
from datetime import date
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import risk

summarize = runpy.run_path(str(Path(__file__).with_name("scan-summary.py")))["summarize"]


class RiskTest(unittest.TestCase):
    def setUp(self):
        self.commit = "c" * 40
        self.identity = dict(revision="a" * 40, image_id="sha256:" + "b" * 64,
                             archive_sha256="d" * 64, platform="linux/arm64")
        self.today = date(2027, 1, 1)
        self.comment = dict(id=123, user={"id": risk.OWNER_ID}, commit_id=self.commit,
                            created_at="2027-01-01T00:00:00Z", updated_at="2027-01-01T00:00:00Z",
                            body=risk.request_text(self.identity) + "2027-01-31")
        self.finding = dict(VulnerabilityID="CVE-2026-6653", PkgName="libxml2", Status="affected",
                            InstalledVersion=risk.LIBXML_VERSION, Severity="CRITICAL")
        self.report = dict(SchemaVersion=2, ArtifactType="container_image",
                           Metadata=dict(ImageID=self.identity["image_id"], ImageConfig={"architecture": "arm64"}),
                           Results=[{"Class": "os-pkgs", "Type": "debian", "Vulnerabilities": [self.finding]},
                                    {"Type": "gemspec"}, {"Type": "node-pkg"}])

    def decide(self, *comments):
        return risk.decision(comments, self.commit, self.identity, self.today)

    def test_exact_owner_and_expiry(self):
        self.assertEqual(self.decide(self.comment), (date(2027, 1, 31), 123))
        self.today = date(2027, 1, 31)
        self.assertIsNone(self.decide(self.comment))
        self.today = date(2026, 12, 31)
        self.assertIsNone(self.decide(self.comment))

    def test_wrong_author_commit_edit_or_duration(self):
        for change in [dict(user={"id": 1}), dict(commit_id="e" * 40), dict(path="Gemfile"),
                       dict(updated_at="2027-01-02T00:00:00Z"),
                       dict(body=risk.request_text(self.identity) + "2027-02-01")]:
            self.assertIsNone(self.decide({**self.comment, **change}))
        self.assertIsNone(self.decide(self.comment, self.comment))

    def test_other_artifacts(self):
        for key, value in (("revision", "e" * 40), ("image_id", "sha256:" + "f" * 64),
                           ("archive_sha256", "0" * 64)):
            body = risk.request_text(dict(self.identity, **{key: value})) + "2027-01-31"
            self.assertIsNone(self.decide(dict(self.comment, body=body)))

    def test_rescan_and_revocation(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {
            "RISK_COMMIT": self.commit, "GITHUB_REPOSITORY": risk.REPOSITORY,
            "GITHUB_SHA": self.identity["revision"], "GITHUB_STEP_SUMMARY": root + "/summary"
        }), patch("risk.subprocess.check_output") as api:
            def scan():
                return summarize(self.report, self.today, self.identity)[1]

            api.return_value = "[[]]"
            self.assertEqual(scan(), 1)
            api.return_value = json.dumps([[], [self.comment]])
            self.assertEqual(scan(), 0)
            self.assertEqual(api.call_args.args[0][-1],
                             f"repos/{risk.REPOSITORY}/commits/{self.commit}/comments?per_page=100")
            api.return_value = "[[]]"
            self.assertEqual(scan(), 1)
            api.side_effect = subprocess.CalledProcessError(1, "gh")
            with self.assertRaises(subprocess.CalledProcessError):
                scan()

    def test_other_blockers_and_fixes_cannot_be_waived(self):
        with patch.dict(os.environ, RISK_COMMIT=self.commit), patch("risk.review") as review:
            for field in ("PkgName", "InstalledVersion", "Status", "FixedVersion", "VulnerabilityID"):
                with patch.dict(self.finding, {field: "different"}):
                    self.assertEqual(summarize(self.report, self.today, self.identity)[1], 1)
            self.report["Results"][0]["Vulnerabilities"].append(dict(self.finding, VulnerabilityID="other"))
            self.assertEqual(summarize(self.report, self.today, self.identity)[1], 2)
            review.assert_not_called()


if __name__ == "__main__":
    unittest.main()
