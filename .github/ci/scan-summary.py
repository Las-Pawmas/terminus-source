"""Summarize Trivy findings and enforce the private deployment review policy."""

import collections
from datetime import date, datetime, timezone
import json
import os
import sys

import risk


def summarize(report, today=None, identity=None):
    today = today or datetime.now(timezone.utc).date()
    expiry = None
    eligible = 0
    if identity is not None and (report["ArtifactType"] != "container_image"
                                 or report["Metadata"]["ImageID"] != identity["image_id"]):
        raise ValueError("Trivy scanned a different image")
    if report["SchemaVersion"] != 2 or not report["Results"]:
        raise ValueError("Missing scan targets or unsupported Trivy schema")
    targets = report["Results"]
    if report["ArtifactType"] in ("filesystem", "repository"):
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
            if severity == "CRITICAL":
                if risk.eligible(target, finding):
                    eligible += 1
                blockers[severity] += 1
            elif severity == "HIGH":
                if fix or finding.get("Status") not in ("affected", "fix_deferred", "will_not_fix"):
                    blockers[severity] += 1
    if (eligible == 1 and sum(blockers.values()) == 1 and identity is not None
            and risk.approved(report["Metadata"], identity, today)):
        expiry = risk.EXPIRY
        blockers["CRITICAL"] -= 1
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
    if expiry:
        lines.append(f"CVE-2026-6653 accepted for private ARM64 use until {expiry} 00:00 UTC.")
    if counts["UNKNOWN", True] or counts["UNKNOWN", False]:
        lines.append("Unrated findings require manual review before promotion.")
    return "\n".join(lines), blocked


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as source:
        report = json.load(source)
    identity = None
    if os.environ.get("CANDIDATE_IDENTITY"):
        with open(os.environ["CANDIDATE_IDENTITY"], encoding="utf-8") as source:
            identity = json.load(source)
    summary, blocked = summarize(report, identity=identity)
    if identity is not None and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print("review=blocked" if blocked else "review=scanned", file=output)
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            print(summary, file=output)
    sys.exit(1 if blocked else 0)
