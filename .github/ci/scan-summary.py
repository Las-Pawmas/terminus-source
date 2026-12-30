"""Summarize a HIGH/CRITICAL Trivy report without waiving any findings."""

import collections
import json
import os
import sys


def summarize(report):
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
    counts = collections.Counter()
    advisories = set()
    for target in report["Results"]:
        for finding in target.get("Vulnerabilities", []):
            severity = finding["Severity"]
            if severity not in ("HIGH", "CRITICAL"):
                raise ValueError("Unexpected severity in filtered scan")
            advisories.add(finding["VulnerabilityID"])
            counts[severity, bool(finding.get("FixedVersion"))] += 1
    total = sum(counts.values())
    lines = [
        "### Vulnerability review",
        "",
        "| Severity | Fix listed | No fix listed |",
        "| --- | ---: | ---: |",
    ]
    for level in ("CRITICAL", "HIGH"):
        lines.append(f"| {level} | {counts[level, True]} | {counts[level, False]} |")
    lines.extend(["", f"Findings: {total} · Distinct advisory IDs: {len(advisories)}",
                  "", "Release blocked by findings." if total else "No high or critical findings."])
    return "\n".join(lines), total


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as source:
        summary, total = summarize(json.load(source))
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            print(summary, file=output)
    sys.exit(1 if total else 0)
