"""Summarize Trivy findings and enforce the private deployment review policy."""

import collections
from datetime import date, datetime, timezone
import json
import os
import sys


PRIVATE_IMAGE_IDS = (
    "sha256:4eea3c6503832cfd71e95dd2579c299e28caf418f4fe8d7fa5c472bd9356b817",
    "sha256:d925a729b6e5d93c6e585100fd82d6c49a9a6ed6d380ea58fc976be1110a4869",
)
LIBXML_VERSION = "2.12.7+dfsg+really2.9.14-2.1+deb13u3"


def accepted_xml_risk(report, target, finding, today):
    metadata = report.get("Metadata", {})
    return (
        date(2026, 12, 30) <= today < date(2027, 1, 29)
        and report["ArtifactType"] == "container_image"
        and metadata.get("ImageID") in PRIVATE_IMAGE_IDS
        and metadata.get("ImageConfig", {}).get("architecture") == "arm64"
        and target.get("Class") == "os-pkgs" and target.get("Type") == "debian"
        and finding["VulnerabilityID"] == "CVE-2026-6653"
        and finding.get("PkgName") == "libxml2"
        and finding.get("InstalledVersion") == LIBXML_VERSION
        and finding.get("Status") == "affected"
        and not finding.get("FixedVersion")
    )


def summarize(report, today=None):
    today = today or datetime.now(timezone.utc).date()
    accepted = 0
    if report["SchemaVersion"] != 2 or not report["Results"]:
        raise ValueError("Missing scan targets or unsupported Trivy schema")
    targets = report["Results"]
    if report["ArtifactType"] == "filesystem":
        expected = {("bundler", "Gemfile.lock"), ("npm", "package-lock.json")}
        if not expected.issubset({(t.get("Type"), t.get("Target")) for t in targets}):
            raise ValueError("Trivy did not report both application lockfiles")
    elif report["ArtifactType"] == "container_image":
        if not any(t["Class"] == "os-pkgs" for t in targets):
            raise ValueError("No OS package scan in runtime image")
        if not {"gemspec", "node-pkg"}.issubset({t.get("Type") for t in targets}):
            raise ValueError("Missing Ruby or Node image inventory")
    else:
        raise ValueError("Unexpected scan type")
    levels = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN")
    blockers = collections.Counter()
    counts = collections.Counter()
    advisories = set()
    for target in report["Results"]:
        for finding in target.get("Vulnerabilities", []):
            severity = finding["Severity"]
            advisory = finding["VulnerabilityID"]
            fix = finding.get("FixedVersion", "")
            if severity not in levels or not isinstance(advisory, str) or not advisory.strip():
                raise ValueError("Invalid severity or advisory ID")
            if not isinstance(fix, str) or (fix and not fix.strip()):
                raise ValueError("Invalid fixed version")
            advisories.add(advisory)
            counts[severity, bool(fix)] += 1
            if severity == "CRITICAL" and accepted_xml_risk(report, target, finding, today):
                accepted += 1
            elif severity == "CRITICAL":
                blockers[severity] += 1
            elif severity == "HIGH":
                if fix or finding.get("Status") not in ("affected", "fix_deferred", "will_not_fix"):
                    blockers[severity] += 1
    blocked = sum(blockers.values())
    total = sum(counts.values())
    lines = [
        "### Vulnerability review",
        "",
        "| Severity | Fix listed | No fix listed | Blocking |",
        "| --- | ---: | ---: | ---: |",
    ]
    for level in levels:
        lines.append(f"| {level} | {counts[level, True]} | {counts[level, False]} | {blockers[level]} |")
    lines.extend(["", f"Findings: {total} · Distinct advisory IDs: {len(advisories)}",
                  "", f"Blocking findings: {blocked}"])
    if accepted:
        lines.append("CVE-2026-6653 accepted for private ARM64 use until 2027-01-29 00:00 UTC.")
    if counts["UNKNOWN", True] or counts["UNKNOWN", False]:
        lines.append("Unrated findings require manual review before promotion.")
    return "\n".join(lines), blocked


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as source:
        report = json.load(source)
    summary, blocked = summarize(report)
    if os.environ.get("CANDIDATE_IDENTITY"):
        with open(os.environ["CANDIDATE_IDENTITY"], encoding="utf-8") as source:
            expected = json.load(source)["image_id"]
        if report["ArtifactType"] != "container_image" or report["Metadata"]["ImageID"] != expected:
            raise ValueError("Trivy scanned a different image")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                print("review=blocked" if blocked else "review=scanned", file=output)
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            print(summary, file=output)
    sys.exit(1 if blocked else 0)
