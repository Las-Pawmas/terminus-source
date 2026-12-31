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

## Recheck a retained archive

The two historical local decisions above never authorize CI candidates. The automated review path covers only one unpatched, affected Debian libxml2 finding for CVE-2026-6653 at the exact version above on private Linux ARM64. Any additional blocker, listed fix or version change requires remediation or separate review.

1. Inspect the failed **Scan retained ARM64 candidate** job and its run summary. Independently confirm the trusted build SHA, checksum, image ID, private access and continued lack of a fix. Review the denial-of-service risk and mitigations below. Never post credentials or private configuration.
2. If accepting that risk, the owner (GitHub account ID 217387936) posts the single generated line as a new general comment on the linked **commit**, replacing only YYYY-MM-DD with the exclusive UTC expiry, at most 30 calendar days from creation. This is a public record. PR runs link to the head commit while binding the decision to the tested merge revision. Release runs link to their own push commit. Never copy a PR approval to a new image.
3. Within the three-day retention window, rerun the failed scan job and its dependents in the same run. Do not rerun the successful build. The scan downloads the same artifact ID, verifies the bytes, refreshes Trivy and reads the decision from GitHub. Edited, duplicate active, deleted, expired or mismatched decisions cannot authorize the candidate. Delete the comment to revoke before the next check. If GitHub cannot supply the archive or decision, stop.
4. Inspect the new summary and review all unrated findings. The separate ghcr-release approval remains mandatory for publishing. The publisher rechecks acceptance against a fresh scan. No decision authorizes AWS deployment.

## Current XML review

[Debian tracks CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) in the runtime system libxml2. ImageMagick links this library. The image uploader invokes MiniMagick for metadata and validates PNG and BMP. The validation alone does not establish that other decoders cannot run during metadata extraction.

The image loads `config/imagemagick/policy.xml` alongside Debian's resource limits. It disables external delegates and limits codecs to the formats and internal operations needed for uploads, metadata and rendering. The build and CI run `bash scripts/check-imagemagick` to verify supported formats and require explicit policy denials for GIF and SVG samples disguised as PNG. Run the same check inside the candidate as the application user after changing the base image or policy.

Keep the XML finding open. These tests cover specific ImageMagick operations. Other library consumers and permitted codecs still need review. An image-specific exception requires the owner decision described above.

## ARM64 candidate handoff

A candidate is a review artifact. Its existence does not authorize deployment. The image job can finish before application and lockfile tests. Check the full workflow result and manual review for the exact source revision. Pull request runs can build a temporary merge commit. Only a reviewed release branch revision can be considered for promotion.

CI records the Linux ARM64 configuration ID, version, checked-out Git SHA and SHA-256 of the uncompressed image archive. The Trivy report must match that configuration ID. CI checks the bytes again after scanning. A complete scan with policy blockers keeps a red job and a blocked candidate for review. The build retains an unreviewed archive before the separate scan. A scanner error, missing inventory or identity mismatch prevents promotion. The scanned label still requires manual review of unrated findings. Treat the contents as public and keep private configuration out of the build.

Download the artifact for the exact workflow run and attempt within three days. Use the archive checksum from the trusted build step and the revision from the run, independently of the downloaded identity file. Use a reviewed copy of the verifier. The ZIP checksum and registry manifest digest are different values.

```sh
python3 .github/ci/artifact.py verify ./candidate "$REVISION" 0.90.0 "$ARCHIVE_SHA256"
```

Stop on any mismatch. Never replace an expired archive with a rebuild under the old approval. A checksum verifies byte identity and does not establish who produced an image.

## GHCR publication checklist

The only configured destination is `ghcr.io/las-pawmas/terminus-source`. Keep the package private unless the owner approves public access. Treat Actions artifacts from the public source repository as public. A private package cannot make a previously uploaded candidate confidential.

1. Confirm package ownership, visibility and the workflow repository's write access. If absent, confirm the organization permits private package creation. An authorization error leaves inventory unknown. Check the inherited publisher is retired on all release paths before tagging.
2. Use a reviewed push run of `.github/workflows/ci.yml` on `Las-Pawmas/terminus-source` branch `las-pawmas`. Match the approved commit, run ID, attempt and artifact ID. Reject pull request builds, synthetic revisions, expired archives and missing or failed checks. If an image is blocked, retain its bytes for review only. Resolve the finding or explicitly approve an image-specific exception and revalidate those exact bytes before considering promotion.
3. Use the handoff verification above. The source label check catches mistakes but cannot authenticate the producer. Record the local k3s validation, current scan review and explicit owner approval for this image. Use the GitHub environment `ghcr-release` for any future publishing job. It allows only the `las-pawmas` branch and requires review by `bhineline`. The owner may manually approve their own release requests. Administrator bypass is enabled. The environment only applies to jobs that explicitly reference it. Keep repository token defaults read-only.
4. Grant only the publishing job package write permission. Use the Actions job token for GHCR. Fix the destination in reviewed workflow code. Reject an existing version tag that resolves to different content. Copy the verified archive without rebuilding. Never push a floating latest tag.
5. Record the registry manifest digest. Pull by digest and verify the ARM64 configuration ID and ordered layer identities against the candidate. Validate on local k3s. Keep cluster pull credentials read-only and outside Git. AWS deployment requires separate approval.


## Operating the protected publish job

The publish job belongs to the same CI run as the build. It is skipped for pull requests and for any missing or unsuccessful prerequisite. The release branch push must still be current when publishing begins.

Before approving in GitHub, confirm the commit, run attempt, artifact ID, archive SHA-256, current policy findings and local k3s results. Confirm that the package is private or that private first creation is permitted. Reject the job if any evidence is missing. Approve within the three-day artifact lifetime. The self-review option still requires a deliberate review. Do not use administrator bypass.

After approval the runner downloads the exact artifact ID, checks the archive and reruns both scans. Only the publish job receives package write access. It uses a temporary registry login and checksum-pinned crane to validate the archive and push a single version and revision tag. Missing registry permissions stop the job. Existing tags are rejected. This check cannot prevent a separate external writer racing the upload, so restrict other writers.

A failed job after upload may leave an image in GHCR. Inspect the tag, visibility and digest before retrying. Never replace the tag or deploy an unverified image. Use the verified manifest digest from the successful job summary for subsequent local pull tests. No Kubernetes changes occur here.
