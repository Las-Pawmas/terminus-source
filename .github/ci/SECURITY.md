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

On 2026-12-31 the Las Pawmas owner approved a fixed 30-day exception for CVE-2026-6653 in Debian libxml2 `2.12.7+dfsg+really2.9.14-2.1+deb13u3`. The window starts on December 31 UTC and expires **2027-01-30 at 00:00 UTC**. It covers private Linux ARM64 builds in Las-Pawmas/terminus-source. It supersedes the prior image ID and public commit comment procedures. Rebuilds never extend the window.

The scan continues to display the critical finding. Only one affected, unpatched match can be accepted. A listed fix, version or status mismatch, another blocker, or expiry prevents acceptance. A clean image needs no exception. The final build checks the pinned ImageMagick policy digest and runs format tests as the application user before recording the policy label. CI checks the label and configuration path in the scanned image along with candidate identity. This relies on the reviewed build and archive verification.

The workflow assumes the approved private deployment scope. Set the repository variable `TERMINUS_EXPOSURE` to `public` before changing exposure or `hold` to suspend the exception. Only the exact value `private` qualifies. The workflow defaults to private when the variable is unset. Cancel pending releases when revoking approval. CI cannot inspect the live network. Confirm private access, review unrated findings and check for patches before promotion. Reassess at expiry or sooner if circumstances change. Renewal requires a new owner decision.

## Recheck a retained archive

Within three days, a failed scan may be rerun against its original retained archive. The workflow verifies the bytes and applies the policy in that revision. A workflow change requires a new run on the updated revision. The publisher repeats the scan after separate environment approval. No exception authorizes publication or deployment.

## Current XML review

[Debian tracks CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) in the runtime system libxml2. ImageMagick links this library. The image uploader invokes MiniMagick for metadata and validates PNG and BMP. The validation alone does not establish that other decoders cannot run during metadata extraction.

The image loads `config/imagemagick/policy.xml` alongside Debian's resource limits. It disables external delegates and limits codecs to the formats and internal operations needed for uploads, metadata and rendering. The build and CI run `bash scripts/check-imagemagick` to verify supported formats and require explicit policy denials for GIF and SVG samples disguised as PNG. Run the same check inside the candidate as the application user after changing the base image or policy.

Keep the XML finding open. These tests cover specific ImageMagick operations. Other library consumers and permitted codecs still need review. The exception accepts residual denial-of-service risk only within the scope above.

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
2. Use a reviewed push run of `.github/workflows/ci.yml` on `Las-Pawmas/terminus-source` branch `las-pawmas`. Match the approved commit, run ID, attempt and artifact ID. Reject pull request builds, synthetic revisions, expired archives and missing or failed checks. If an image is blocked, retain its bytes for review only. Resolve blockers and revalidate the exact bytes before considering promotion.
3. Use the handoff verification above. The source label check catches mistakes but cannot authenticate the producer. Record the local k3s validation, current scan review and explicit owner approval for this image. Use the GitHub environment `ghcr-release` for any future publishing job. It allows only the `las-pawmas` branch and requires review by `bhineline`. The owner may manually approve their own release requests. Administrator bypass is enabled. The environment only applies to jobs that explicitly reference it. Keep repository token defaults read-only.
4. Grant only the publishing job package write permission. Use the Actions job token for GHCR. Fix the destination in reviewed workflow code. Reject an existing version tag that resolves to different content. Copy the verified archive without rebuilding. Never push a floating latest tag.
5. Record the registry manifest digest. Pull by digest and verify the ARM64 configuration ID and ordered layer identities against the candidate. Validate on local k3s. Keep cluster pull credentials read-only and outside Git. AWS deployment requires separate approval.


## Operating the protected publish job

The publish job belongs to the same CI run as the build. It is skipped for pull requests and for any missing or unsuccessful prerequisite. The release branch push must still be current when publishing begins.

Before approving in GitHub, confirm the commit, run attempt, artifact ID, archive SHA-256, current policy findings and local k3s results. Confirm that the package is private or that private first creation is permitted. Reject the job if any evidence is missing. Approve within the three-day artifact lifetime. The self-review option still requires a deliberate review. Do not use administrator bypass.

After approval the runner downloads the exact artifact ID, checks the archive and reruns both scans. Only the publish job receives package write access. It uses a temporary registry login and checksum-pinned crane to validate the archive and push a single version and revision tag. Missing registry permissions stop the job. Existing tags are rejected. This check cannot prevent a separate external writer racing the upload, so restrict other writers.

A failed job after upload may leave an image in GHCR. Inspect the tag, visibility and digest before retrying. Never replace the tag or deploy an unverified image. Use the verified manifest digest from the successful job summary for subsequent local pull tests. No Kubernetes changes occur here.
