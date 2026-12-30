# Las Pawmas release vulnerability review

## Current decision

Keep the instrumentation PR in draft while checks are pending or failing. Both the source dependency scan and the final image scan must complete successfully for the proposed revision before promotion. The workflow reports failures. Enforcing required checks at the GitHub branch level is a separate repository setting.

| Result | Release decision | Next action |
| --- | --- | --- |
| Pending, cancelled, missing inventory or scanner error | Hold | Restore coverage and rerun. |
| High or critical with a listed fix | Block | Update the affected dependency, rebuild, test and rescan. |
| High or critical without a listed fix | Block | Check vendor status, runtime use and possible removal or containment. Reassess when the package or advisory changes. |
| Neither scan reports high or critical findings | Continue review | Verify application checks and the artifact identity. Production deployment still needs explicit owner approval. |

The Trivy severity filter covers high and critical findings only. Compare package and advisory IDs across builds. Count unique advisories separately because multiple binary packages can share one advisory. A missing fixed version means the scanner has no listed fix for that package. It does not establish safety or rule out a safer base image.

## Review procedure

1. Record the commit, target platform, image digest, scanner and database versions. For comparisons use the same database, then rescan with fresh data before release.
2. Review critical findings first. Identify the installed package, vendor status, input path, privileges, actual runtime use and impact. Keep unverified reachability open.
3. Prefer a supported patch or removing an unnecessary package. Test relevant behavior with benign data. Repeat both scans and compare the results.
4. Keep sensitive details out of public logs. Report counts and vendor links. Never include credentials, user data or private configuration.

## Exceptions

No exceptions are active. An exception proposal must identify the exact advisory, package, affected version and image, evidence, mitigation, owner, review date and expiration. Record explicit owner approval before any policy change. A written proposal alone cannot turn a failed scan into a pass. Do not suppress an entire severity, vendor or all unpatched findings.

## Current XML review

[Debian tracks CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) in the runtime system libxml2. ImageMagick links this library. The image uploader invokes MiniMagick for metadata and validates PNG and BMP. The validation alone does not establish that other decoders cannot run during metadata extraction. Keep this finding open. Evaluate a runtime image policy that restricts decoders to the formats required for uploads and rendering, then validate actual upload, conversion and preview workflows. A mitigation does not remove the vulnerable package.
