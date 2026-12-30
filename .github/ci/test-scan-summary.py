"""Exercise the scanner reporting policy without network access."""
import runpy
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


class ScanSummaryTest(unittest.TestCase):
    def test_required_targets(self):
        for kind, targets in TARGETS.items():
            report = dict(SchemaVersion=2, ArtifactType=kind, Results=targets)
            self.assertEqual(summarize(report)[1], 0)
            for i, target in enumerate(targets):
                with self.subTest(target=target), self.assertRaises(ValueError):
                    summarize(dict(report, Results=targets[:i] + targets[i + 1:]))

    def test_unpatched_and_fixable_findings_both_block(self):
        for level in ("HIGH", "CRITICAL"):
            for fix in ("", "1.2.3"):
                with self.subTest(level=level, fix=fix):
                    finding = dict(Severity=level, FixedVersion=fix, VulnerabilityID="example")
                    targets = [dict(t, Vulnerabilities=[finding]) for t in TARGETS["filesystem"]]
                    summary, total = summarize(dict(SchemaVersion=2, ArtifactType="filesystem", Results=targets))
                    self.assertEqual(total, 2)
                    self.assertIn("Distinct advisory IDs: 1", summary)
                    self.assertIn(f"| {level} | " + ("2 | 0 |" if fix else "0 | 2 |"), summary)


if __name__ == "__main__":
    unittest.main()
