"""Exercise the scanner reporting policy without network access."""
from datetime import date
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

summarize = runpy.run_path(str(Path(__file__).with_name("scan-summary.py")))["summarize"]
TARGETS = {
    "filesystem": [
        {"Type": "bundler", "Target": "Gemfile.lock"},
        {"Type": "npm", "Target": "package-lock.json"},
    ],
    "container_image": [
        {"Class": "os-pkgs", "Type": "debian"},
        {"Class": "lang-pkgs", "Type": "gemspec"},
        {"Class": "lang-pkgs", "Type": "node-pkg"},
    ],
}


# Trivy labels a committed Git checkout as a repository.
TARGETS["repository"] = TARGETS["filesystem"]


class ScanSummaryTest(unittest.TestCase):
    def test_unknown_type_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unexpected scan type"):
            summarize(dict(SchemaVersion=2, ArtifactType="unknown", Results=TARGETS["filesystem"]))

    def test_required_targets(self):
        for kind, targets in TARGETS.items():
            report = dict(SchemaVersion=2, ArtifactType=kind, Results=targets)
            self.assertEqual(summarize(report)[1], 0)
            for i, target in enumerate(targets):
                with self.subTest(target=target), self.assertRaises(ValueError):
                    summarize(dict(report, Results=targets[:i] + targets[i + 1:]))

    def test_release_decisions(self):
        for level in ("HIGH", "CRITICAL", "MEDIUM", "LOW", "UNKNOWN"):
            for fix in ("", "1.2.3"):
                with self.subTest(level=level, fix=fix):
                    finding = dict(Status="affected", Severity=level, FixedVersion=fix, VulnerabilityID="example")
                    targets = [dict(t, Vulnerabilities=[finding]) for t in TARGETS["filesystem"]]
                    summary, blocked = summarize(dict(SchemaVersion=2, ArtifactType="filesystem", Results=targets))
                    hold = level == "CRITICAL" or (level == "HIGH" and fix)
                    self.assertEqual(blocked, 2 if hold else 0)
                    self.assertIn("Distinct advisory IDs: 1", summary)
                    self.assertIn(f"| {level} | " + ("2 | 0 |" if fix else "0 | 2 |"), summary)


    def test_high_status(self):
        for status in (None, "unknown", "fixed", "fix_deferred", "will_not_fix"):
            finding = dict(Status=status, Severity="HIGH", VulnerabilityID="example")
            targets = [dict(t, Vulnerabilities=[finding]) for t in TARGETS["filesystem"]]
            report = dict(SchemaVersion=2, ArtifactType="filesystem", Results=targets)
            self.assertEqual(summarize(report)[1], 0 if status in ("fix_deferred", "will_not_fix") else 2)
            finding["FixedVersion"] = None
            with self.assertRaises(ValueError):
                summarize(report)


    def test_scan_matches_candidate_before_retention(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            identity, report, output = (root / name for name in ("identity", "report", "output"))
            identity.write_text(json.dumps({"image_id": "built"}))
            env = dict(os.environ, CANDIDATE_IDENTITY=str(identity), GITHUB_OUTPUT=str(output))
            env.pop("GITHUB_STEP_SUMMARY", None)
            for image, expected in (("other", ""), ("built", "review=scanned"),
                                    ("built", "review=blocked")):
                targets = [dict(t) for t in TARGETS["container_image"]]
                if expected == "review=blocked":
                    targets[0]["Vulnerabilities"] = [dict(Severity="CRITICAL", VulnerabilityID="test")]
                report.write_text(json.dumps(dict(SchemaVersion=2, ArtifactType="container_image",
                                                  Metadata={"ImageID": image}, Results=targets)))
                output.write_text("")
                result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("scan-summary.py"), report],
                                        env=env, capture_output=True)
                self.assertEqual(result.returncode == 0, expected == "review=scanned")
                self.assertEqual(output.read_text().strip(), expected)

    def test_private_candidate_exception(self):
        metadata = dict(ImageID="sha256:4eea3c6503832cfd71e95dd2579c299e28caf418f4fe8d7fa5c472bd9356b817",
                        ImageConfig={"architecture": "arm64"})
        for image_id in (metadata["ImageID"], "sha256:d925a729b6e5d93c6e585100fd82d6c49a9a6ed6d380ea58fc976be1110a4869"):
            with self.subTest(image_id=image_id):
                self.check_private_image(dict(metadata, ImageID=image_id))

    def check_private_image(self, metadata):
        finding = dict(Severity="CRITICAL", VulnerabilityID="CVE-2026-6653",
                       PkgName="libxml2", Status="affected",
                       InstalledVersion="2.12.7+dfsg+really2.9.14-2.1+deb13u3")
        targets = [dict(t) for t in TARGETS["container_image"]]
        targets[0]["Vulnerabilities"] = [finding]
        report = dict(SchemaVersion=2, ArtifactType="container_image", Metadata=metadata, Results=targets)
        self.assertEqual(summarize(report, date(2026, 12, 29))[1], 1)
        self.assertEqual(summarize(report, date(2026, 12, 30))[1], 0)
        today = date(2027, 1, 28)
        summary, blocked = summarize(report, today)
        self.assertEqual(blocked, 0)
        self.assertIn("CVE-2026-6653 accepted", summary)
        self.assertEqual(summarize(report, date(2027, 1, 29))[1], 1)
        for obj, key in [(metadata, "ImageID"), (metadata["ImageConfig"], "architecture"),
                         *[(finding, k) for k in (*finding, "FixedVersion") if k != "Severity"]]:
            original = obj.copy()
            obj[key] = "different"
            self.assertEqual(summarize(report, today)[1], 1)
            obj.clear()
            obj.update(original)


if __name__ == "__main__":
    unittest.main()
