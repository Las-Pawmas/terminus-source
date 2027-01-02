"""Exercise the scanner reporting policy without network access."""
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

if __name__ == "__main__":
    unittest.main()
