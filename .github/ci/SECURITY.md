# Las Pawmas release vulnerability review

## Current decision

Keep the instrumentation PR in draft while checks are pending or failing. Both the source dependency scan and the final image scan must complete successfully for the proposed revision before promotion. The workflow reports failures. Enforcing required checks at the GitHub branch level is a separate repository setting.

| Result | Release decision | Next action |
| --- | --- | --- |
| Pending, cancelled, missing inventory or scanner error | Hold | Restore coverage and rerun. |
| High or critical with a listed fix | Block | Update the affected dependency, rebuild, test and rescan. |
| Critical without a listed fix | Block | Require explicit owner acceptance of a specific, expiring exception. |
| High without a listed fix | Monitor | Track affected, fix_deferred and will_not_fix findings. Block missing or inconsistent status. |
| Medium or low | Report | Review during maintenance. |
| Unknown severity | Manual review before promotion | Investigate vendor ratings and runtime exposure. CI reports these separately without automatically failing. |
| No blockers and review complete | Continue review | Verify application checks and artifact identity. Production deployment still needs explicit owner approval. |

This policy assumes private access. Reassess before changing exposure. Scan all severities on every build. Compare package and advisory IDs across builds. Count unique advisories separately because multiple binary packages can share one advisory. A missing fixed version means the scanner has no listed fix for that package. It does not establish safety or rule out a safer base image.

## Review procedure

1. Record the commit, target platform, image digest, scanner and database versions. For comparisons use the same database, then rescan with fresh data before release.
2. Review critical findings first. Identify the installed package, vendor status, input path, privileges, actual runtime use and impact. Keep unverified reachability open.
3. Prefer a supported patch or removing an unnecessary package. Test relevant behavior with benign data. Repeat both scans and compare the results.
4. Keep sensitive details out of public logs. Report counts and vendor links. Never include credentials, user data or private configuration.

## Exceptions

On 2026-12-30 the Las Pawmas owner accepted the XML denial-of-service risk for 30 UTC calendar days, expiring at 2027-01-29 00:00 UTC. The original approval covers private ARM64 use of image ID `sha256:4eea3c6503832cfd71e95dd2579c299e28caf418f4fe8d7fa5c472bd9356b817` with Debian libxml2 `2.12.7+dfsg+really2.9.14-2.1+deb13u3` affected by CVE-2026-6653 without a listed fix. Keep access private. CI checks image identity but cannot verify network access. The owner must review before promotion, any exposure change or expiry. Rescan with fresh data and patch when available. No deployment is authorized.

On 2026-12-30 the owner extended the same acceptance to private ARM64 image ID `sha256:d925a729b6e5d93c6e585100fd82d6c49a9a6ed6d380ea58fc976be1110a4869` after the dependency rebuild. The scan confirmed the same advisory, Debian package version and affected status without a listed fix. Both approvals expire at 2027-01-29 00:00 UTC. No other build inherits approval. These are image configuration IDs, distinct from registry manifest digests.

An exception proposal must identify the exact advisory, package, affected version and image, evidence, mitigation, owner, review date and expiration. Record explicit owner approval before any policy change. A written proposal alone cannot turn a failed scan into a pass. Do not suppress an entire severity, vendor or all unpatched findings.

## Current XML review

[Debian tracks CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) in the runtime system libxml2. ImageMagick links this library. The image uploader invokes MiniMagick for metadata and validates PNG and BMP. The validation alone does not establish that other decoders cannot run during metadata extraction. Keep this finding open. Evaluate a runtime image policy that restricts decoders to the formats required for uploads and rendering, then validate actual upload, conversion and preview workflows. A mitigation does not remove the vulnerable package.

## ARM64 candidate handoff

A candidate is a review artifact. Its existence does not authorize deployment. The image job can finish before application and lockfile tests. Check the full workflow result and manual review for the exact source revision. Pull request runs can build a temporary merge commit. Only a reviewed release branch revision can be considered for promotion.

CI records the Linux ARM64 configuration ID, version, checked-out Git SHA and SHA-256 of the uncompressed image archive. The Trivy report must match that configuration ID. CI checks the bytes again after scanning. A complete scan with policy blockers keeps a red job and a blocked candidate for review. A scanner error, missing inventory or identity mismatch prevents retention. The scanned label still requires manual review of unrated findings. Treat the contents as public and keep private configuration out of the build.

Download the artifact for the exact workflow run and attempt within three days. Use the archive checksum from the trusted build step and the revision from the run, independently of the downloaded identity file. Use a reviewed copy of the verifier. The ZIP checksum and registry manifest digest are different values.

```sh
python3 .github/ci/artifact.py verify ./candidate "$REVISION" 0.90.0 "$ARCHIVE_SHA256"
```

Stop on any mismatch. Never replace an expired archive with a rebuild under the old approval. A checksum verifies byte identity and does not establish who produced an image.
