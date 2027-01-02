## Las Pawmas — Implementation Roadmap

Maintain this document as the living implementation plan. Record completed steps, decisions, validation results, blockers and next actions as the project progresses.

Do not mark work complete without validation.

### Phase 01 — Source Control

Status: Complete (static source assessment).

Completed:
- Forked usetrmnl/terminus into the Las Pawmas organization as terminus-source.
- Cloned the fork locally.
- Configured origin and upstream Git remotes.
- Retrieved upstream release tags.
- Established version 0.90.0 as the initial release baseline.
- Created the las-pawmas branch.
- Published the las-pawmas branch to origin.
- Installed and authenticated Codex in VS Code.
- Opened the repository in VS Code.
- Created AGENTS.md.
- Created GOALS.md and PLANS.md.
- Codex reviewed all three documents and updated AGENTS.md with session, mentoring and approval requirements.
- The owner approved committing and pushing AGENTS.md, GOALS.md and PLANS.md to origin/las-pawmas.
- Verified documentation commit beb200fe on origin/las-pawmas and reviewed the application source against 0.90.0.

Decision and validation:
- Use Codex as the primary engineering workspace. Keep approved architecture in GOALS.md and track proposals and progress here.
- At documentation review, local las-pawmas, tag 0.90.0 and the local origin/las-pawmas reference all pointed to 2d39da92. All three documents were untracked.

Source assessment and validation:
- Only project documentation differed from 0.90.0. Reviewed source and specs without running the application or tests.
- Ruby 4.0.10 and Hanami 3.1 boot via config.ru for Puma and config/sidekiq.rb for workers. config/routes.rb maps requests to app/actions. Business logic lives in app/aspects, with ROM/Sequel repositories over PostgreSQL. Sidekiq and Rack::Attack use Redis clients with Valkey.
- GET /api/display selects a screen and returns an image URL. A fallback can look like HTTP success. Sidekiq jobs in app/jobs can generate screens independently through polling, templating, Chromium capture, conversion and storage.
- spec/app/aspects/extensions/exchanges/refresher_spec.rb confirms prior data can survive fetch failures. refreshed_at records an attempt, so track successful source updates separately. Confirm the expected polling cadence with the owner.
- Cogger supports JSON logs. No existing OpenTelemetry SDK found. Proposed for Phase 06, pending compatibility tests: trace Rack, Sidekiq, PG, Redis clients and HTTP.rb, then measure source freshness, render outcomes and display selection. Filter sensitive fields before export.
- Rake defaults to quality checks and RSpec. The multi-stage Dockerfile defaults to Puma. The Docker workflow targets ghcr.io/usetrmnl/terminus on main pushes and tags. Review the destination before any release trigger.

Owner confirmation: A custom extension polls the Home Assistant REST API directly. The owner approved the instrumentation direction in GOALS.md. Poll cadence and source timestamps remain to be confirmed.

### Phase 02 — Baseline Build

Status: Owner accepted the uninstrumented local environment as ready for instrumentation.

- Reviewed doc/docker.adoc, Dockerfile, compose.yml, entrypoint, manifests and lockfiles. No build, installation or runtime test performed.
- Local macOS is arm64. Platform Terraform declares T4g control plane and worker instances. Target linux/arm64. Step 19 verified the two-node ARM64 cluster.
- Owner selected local k3s on macOS. Homebrew installed Lima 2.3.2. The Mac has 8 CPUs and 16 GiB RAM. Allocate 4 CPUs, 6 GiB RAM and a 50 GiB sparse disk to terminus-dev.
- Use a clean source snapshot of tag 0.90.0 (2d39da92), without OTel or private configuration. Build with BuildKit and import locally into k3s.
- Record source SHA separately from the image ID and reported version. The Dockerfile clones upstream Git metadata, which config/settings.rb reads. Node 24 in Docker differs from .node-version (26.15.1). Base tags and OS packages can change.
- Test using the development target with specs mounted separately because .dockerignore excludes spec. Validate the final image with isolated PostgreSQL and Valkey, synthetic data and no production credentials. Verify asset compilation and migrations explicitly.
- Record image size, startup time, CPU, memory, display latency and render duration under a repeatable workload for comparison in Phase 06.

Local baseline validated 2026-12-30:
- Lima terminus-dev runs Ubuntu 26.10 ARM64 without host directory mounts. k3s v1.37.4+k3s1 uses containerd 2.3.8-k3s1. No Traefik or ServiceLB. Node label las-pawmas.io/terminus-active=true.
- Streamed git archive 0.90.0 into ~/baseline inside the VM. Built localhost/terminus:0.90.0-2d39da92 with nerdctl 2.4.5 and BuildKit 0.35.2. Imported via nerdctl save and sudo k3s ctr images import. Manifest sha256:eb30b67da33285ea274b21905954abf100cf026802d21e8df30f3fddca8dd690, 649 MB content and 2.44 GB builder disk usage.
- Rendered ../terminus/charts/terminus with helm template, release and namespace terminus, config.apiUri=http://localhost:2300, local image and pull policy Never. Applied ~/terminus-local.yaml inside the VM after server dry run. Local terminus-secrets and 5 GiB terminus-data claim are independent of production.
- PostgreSQL, Valkey, web and worker ready with zero restarts. Initial startup probes recovered. HTTP 200 on /up, /login and a compiled asset. The terminus-local systemd service forwards port 2300 on loopback. Stop or resume with limactl stop terminus-dev or limactl start terminus-dev.

- Owner confirmed Lens connectivity and first local account registration.

Home Assistant integration testing and a demo dashboard are out of scope. Automated tests, independent migration checks, performance measurements and full build documentation remain deferred. Retain the uninstrumented image for comparison.

### Phase 03 — Continuous Integration

Status: Step 21 in progress on draft PR #1. The read-only workflow groups Ruby lint and tests, dependency scanning, and native ARM64 BuildKit build and image scanning into three jobs. High and critical findings fail the relevant scan. Test services are disposable and the image archive stays on its runner. Local actionlint and Bash syntax checks passed. [Hosted run 52837902789](https://github.com/Las-Pawmas/terminus-source/actions/runs/52837902789) for 00a177a6 remained queued with no assigned runners during degraded Actions performance.
- Independent Trivy 0.77.0 scan of the commit found three high findings for Nokogiri 1.19.7, present on las-pawmas. The scanner lists 1.19.8 as fixed. Review platform applicability. The existing Step 18 development image had 266 high and six critical findings, including five critical node-undici findings and one critical libxml2 finding with no fixed Debian versions reported. These are scanner results, not evidence of exploitation or results for the pending CI image.
- Step 21B compared the local 0.90.0 baseline (2d39da92) with the instrumented ARM64 image (otel18-02c3c7450c94) and las-pawmas lockfiles with 00a177a6. Trivy 0.77.0 used the same database (2026-12-30 19:15 UTC) with HIGH and CRITICAL filtering. Both images had identical sets of 272 package/version/advisory findings across 150 advisory IDs. Both lockfile scans had the same three Nokogiri findings. This comparison excludes production and the pending hosted build.
- Two Nokogiri findings concern JRuby, while this image uses CRuby. Review the HTML5 finding and validate 1.19.8. Debian libxml2 is linked by ImageMagick, which Terminus uses for uploads and screen conversion. Nokogiri loads its own XML library. Five critical findings concern Debian node-undici. No direct application import was found. All 23 Node package findings are under npm. Evaluate removing redundant Debian npm dependencies while preserving startup asset compilation.
- Step 21C updated only Nokogiri from 1.19.7 to 1.19.8 with a conservative patch resolution. Trivy reported zero high or critical findings for both application lockfiles.
- Steps 21D–E isolated npm in a digest-pinned Node build stage and retained npm and npx for development. The runtime uses Node 26.15.1 from .node-version to compile assets, procps for worker health checks and a digest-pinned Ruby 4.0.10 base. Removed the redundant Debian npm installation, NodeSource setup script and unused tmux. OS package installation and the upstream metadata fetch still depend on external sources at build time.
- Steps 21F–G compared local ARM64 candidate 9ec7536b857b with Step 18 using the same Trivy database. Image size fell from 2.45 to 2.15 GB as reported by nerdctl. Findings fell from 266 high and six critical to 165 high and one critical, across 59 distinct advisory IDs. No new package/advisory pairs. Trivy listed no fixed version for the remaining Debian findings. No exclusions or release exceptions approved.
- CVE-2026-6653 remains in libxml2 linked by ImageMagick. The uploader validates PNG and BMP but invokes MiniMagick for metadata, so format checks alone do not establish that XML parsing is unreachable. Review image processing policy, available patched base images and updated Debian packages before promotion. The scanner gate remains blocking.
- Isolated candidate validation passed as UID 1000. Verified Nokogiri HTML5 parsing, PNG conversion, 107 telemetry route/form cases, asset compilation (43 files), database setup (27 tables), marked health request (200), Valkey PING, Sidekiq process probe and job tracing. Synthetic resources were removed. The existing development and production deployments were unchanged. Full hosted tests remain pending.
- Step 21H documented release review in .github/ci/SECURITY.md and added job summaries separating fixable findings from those with no listed fix. High and critical findings still fail scans. Missing lockfile or OS, Ruby or Node inventories now fail closed. No exceptions granted. Local wrapper tests using cached, checksum-verified Trivy passed clean lockfiles and blocked the original lockfiles and candidate image. All five missing-target tests were rejected. Hosted jobs on fe4ba256 remained queued during GitHub runner delays.
- Step 21I locally tested all-severity reporting for private use. Block critical and fixable high findings, monitor confirmed unpatched highs and require manual review of unrated findings before promotion. No exception granted. Cached Trivy scans rejected the original lockfiles (3 blockers) and passed candidate lockfiles (3 medium, 3 unrated). ARM64 candidate had 1,270 findings across 519 IDs, including 165 unpatched highs, 229 unrated and one blocker (libxml2 CVE-2026-6653). Invalid JSON and all five missing inventories failed. Hosted run 52841706176 for 8511f9e1 was queued. Review unrated advisories with fixes first and revisit XML risk before promotion.
- Step 21J on 2026-12-30 recorded owner acceptance for CVE-2026-6653 only on the private ARM64 candidate identified in .github/ci/SECURITY.md. Expires 2027-01-29 00:00 UTC. Four policy tests passed. Cached local rescan retained the critical finding with zero automatic blockers. Review unrated findings before promotion. New image IDs require separate review.
- Step 21K reviewed the six fixable unrated findings separately. Cached Trivy JSON for the accepted image identified three Psych advisories (GHSA-cc8r-2g8f-7gh9, GHSA-g66p-mmhj-j648, GHSA-jq8v-72r3-49jr). Offline Ruby and Bundler checks both loaded 5.3.1. Design, model and extension imports parse YAML. The three lockfile findings concern SimpleCov 1.3.2 in the quality group, excluded from runtime. RubyGems lists Psych 5.5.5 and SimpleCov 1.3.3. Pending approval, validate these versions in development, test YAML imports and exports, run specs and rescan both inventories including any residual default gem. Reassess XML risk for any new image ID. Other unrated findings remain open. Hosted run 52843128019 was queued.
- Step 21L pinned Psych 5.5.5 and SimpleCov 1.3.3. Bundler resolved date 3.7.1. Local ARM64 runtime image ID sha256:d925a729b6e5d93c6e585100fd82d6c49a9a6ed6d380ea58fc976be1110a4869 and development build succeeded. Gemfile and lockfile checksums match the tested inputs. No deployment.
- Validation used disposable PostgreSQL 18 and Valkey. All 82 focused import/export examples and 107 telemetry route/form checks passed. Stopped the combined RSpec run under VM memory pressure. Reran all specs in 20 groups. All 63 browser examples passed. Overall 2141 of 2143 passed. Two firmware setup specs expect nil but both old and new images return an empty string for an unregistered device API key. Review the contract before changing tests or behavior.
- Cached Trivy comparison cleared all three SimpleCov findings, leaving three medium lockfile findings. Bundled Ruby loaded Psych 5.5.5 and passed a YAML round trip. Plain Ruby still loaded the base image default 5.3.1, retaining three unrated findings with fixes. Image total remained 1270. The prior XML acceptance excludes this new ID, so CVE-2026-6653 blocks release. Reassess the base image, rerun with current scan data and review remaining findings before promotion.
- Step 21M aligned two firmware model expectations with the explicit empty string introduced by d0af2ce8. Runtime behavior is unchanged. The targeted rerun passed 142 firmware, setup request and import/export examples, all 107 telemetry route/form cases and four scan-policy tests. The full suite was not repeated after this test-only correction.
- Trivy 0.77.0 with the December 30 19:15 UTC database reproduced the exact Step 21L image findings. Three medium lockfile findings remain. Keep the image blocked pending a patched libxml2 or new image-specific acceptance. Prefer a supported Ruby base with patched default Psych and validate both plain and bundled Ruby before promotion. No exception transferred.
- Next, inspect hosted logs when GitHub runner scheduling recovers and validate remediation in a separate build before merge. The inherited Docker workflow still targets the original registry on main and tag pushes. Replace it before release work.

- Review existing upstream GitHub Actions workflows before enabling or modifying them.
- Establish an appropriate CI workflow for the Las Pawmas branch.
- Implement automated tests and linting where appropriate.
- Implement dependency and container vulnerability scanning.
- Build versioned container images.
- Publish approved artifacts to GitHub Container Registry.
- Record image digests and build provenance.
- Review permissions, secrets and potential usage costs.

### Phase 04 — Development Environment

Status: Not started.

- Assess existing AWS and Kubernetes resource capacity.
- Determine whether a separate namespace is sufficient or additional infrastructure is justified.
- Prefer a terminus-dev namespace within the existing k3s cluster if capacity permits.
- Establish independent databases, cache, storage, secrets and ingress.
- Implement appropriate resource limits and network isolation.
- Deploy the unmodified Las Pawmas container image.
- Validate application functionality without affecting production.

### Phase 05 — Observability Foundation

Status: Local gateway, infrastructure monitoring and dashboards operational. AWS telemetry delivery remains pending.

- Steps 8A–8C completed. Created private Las-Pawmas/observability with local README and environments/development/values.yaml checkpointed at 299c4cc. Installed gateway chart 0.185.0 with digest-pinned otelcol-k8s 0.167.0 in local observability. Web reached port 4318. Database pod reached its own service but was blocked from the gateway. Gateway egress denied by policy. Early usage sample was 1m CPU and 21 MiB RAM.
- Plan AWS delivery to the Mac over WireGuard. Add environment and cluster attributes, dashboard filters and bounded persistent queues.
- Configure secure OTLP export.
- Collect Kubernetes, container and host telemetry.
- Validate telemetry ingestion.
- Establish resource consumption and telemetry volume baselines.
- Measure AWS egress and storage use before cutover.

### Phase 06 — Application Instrumentation

Status: In progress locally on feature/otel-instrumentation. Local instrumentation and monitoring through Step 18 are deployed. CI validation remains pending.

- Reviewed published gem requirements and pinned opentelemetry-sdk 1.14.0 and opentelemetry-instrumentation-rack 0.32.0. Ruby syntax check passed.
- Step 3B resolved nine new gems in a disposable Linux ARM64 container with Ruby 4.0.10 and Bundler 4.1.3. Gemfile.lock gained 37 lines with no deletions or existing version changes. No instrumentation activated.
- Step 3C passed in a disposable baseline container. The app user could not write to the image's gem cache, so Bundler used a temporary writable copy. All nine OTel gems installed with the lockfile frozen. bundle check passed for the runtime groups, both pinned libraries loaded and the lockfile was byte-identical. No application boot or trace export tested.
- Step 4 passed in a disposable ARM64 container. Ruby 4.0.10 and SDK 1.14.0 emitted one internal root span, terminus.instrumentation.test, to the console. The 250 ms sleep measured 251.014 ms. Verified service terminus-dev, scope las-pawmas.terminus and test.environment=development. Terminus and k3s were unchanged.
- Step 5 passed in a disposable container. Rack 3.2.9 with OTel Rack 0.32.0 emitted one SERVER span named GET for each of two mock requests to /up. Both returned 200. No http.route appeared. Synthetic query and user-agent values appeared despite empty header allowlists. Authorization, cookie, custom header and response body markers were absent.
- Step 6 passed in a disposable container with SDK 1.14.0. A custom exporter wrapper filtered copies of three synthetic Rack spans before in-memory export. Method, status, scheme and IDs survived. Only the explicitly approved test route template survived. Raw paths, query, user agent and unexpected fields were absent from exported spans.
- This tested export filtering only. Rack still captured raw data in memory. The test supplied route values manually. Review span names, exceptions, events, resources and independent logs before external export.
- Step 7B added opt-in Rack tracing in config.ru and config/initializers/opentelemetry.rb. Disposable Ruby 4.0.10 syntax and mock request tests passed with instrumentation disabled and enabled. The synchronous diagnostic exporter writes selected fields to stdout only.
- Step 7C built localhost/terminus:0.90.0-otel7-d5d64f27b9a0 from 0.90.0 plus Gemfile, Gemfile.lock, config.ru and the initializer. Imported manifest sha256:0a90dbd9deb44eb41494ca04cb9cf3bc7f1bfbe34045603b24b84abd5bccbe59 into local k3s only.
- Step 7D patched only the web container of terminus-web in local context terminus-dev, namespace terminus. Set TERMINUS_OTEL_ENABLED=true, OTEL_SERVICE_NAME=terminus-web and OTEL_{TRACES,METRICS,LOGS}_EXPORTER=none. The Recreate rollout restarted the worker on the baseline image. The VM port forward briefly disconnected and recovered. All containers ready.
- All four live requests returned 200. Only GET /up with X-Terminus-Trace: 1 and no query emitted an otel.span record (trace db47ff1344a4f1cf4f1084a1b1680ccf, 2.23 ms). Unmarked /up, marked /login and marked /up with a query produced none. Verified via Kubernetes web logs. No Collector or backend involved.
- Local deployment patch only. Reapplying the original VM manifest restores the baseline. To disable tracing alone, set TERMINUS_OTEL_ENABLED=false on web and roll out. Owner verified Step 7 in Lens.
- Steps 8D–8F completed. Added opentelemetry-exporter-otlp 0.37.1 and tested disabled, console and batched OTLP modes in isolation. Synthetic markers were absent from the protobuf payload.
- Local web patch uses localhost/terminus:0.90.0-otel8-fa0cfc04451a (manifest sha256:d5b2b5a04d6c2b02891fc2c0b49fee4ecfff9e8501143ee4586a4721040ff562), Step 7 settings plus TERMINUS_OTEL_OTLP_ENABLED=true and OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector.observability.svc.cluster.local:4318/v1/traces. Explicit batch processing bypasses automatic exporter selection. Turn off the OTLP flag to return to console only.
- Web and Collector logs matched trace 4619669416e573df375d8aa87090f7fc and span 8ef42d912458ed89. Negative controls stayed silent. Restored basic verbosity in Helm revision 3 and verified one span in the summary.
- Step 9 added PG instrumentation 0.37.2 with statement capture omitted. The local web patch enables TERMINUS_OTEL_APP_TRACING=true on localhost/terminus:0.90.0-otel9-2e2a8615b7d6 (manifest sha256:3f6346fa534a79e804b1c164c2a58654c9f1e003593e47a7d00f1b4931f6f94a). Set this flag to false and roll out for Step 8 tracing behavior. The worker remains on the baseline.
- Automatic GET coverage includes /api/display and the device, screen and playlist collections and numeric detail routes under both the UI and API. Paths are matched against a fixed allowlist before Hanami routing. Queries, login and ordinary health probes stay excluded. The marked /up test remains available.
- Validation passed with bundle exec ruby spec/telemetry_smoke.rb in the isolated image. Live local /devices/987654 redirected to login and emitted /devices/:id. The synthetic missing device returned the expected 404. Web and gateway trace 275aa3bf715adde394dc5ec68c89a325 contained GET /api/display (5.385 ms) and its PostgreSQL SELECT child (0.525 ms). No test marker or SQL text appeared in the inspected telemetry. Restored gateway summary logging in revision 5.
- Authenticated Terminus page rendering and valid device delivery remain untested.
- Step 10 deployed monolithic Tempo 3.1.2 (chart 3.2.2, 5 GiB, 24h retention) and Grafana OSS 13.4.1 (chart 15.7.1, 1 GiB) in local observability. Gateway revision 6 exports to Tempo over OTLP/HTTP and keeps basic debug counts. Policy permits gateway DNS and Tempo only. No external export. Lima and grafana-local.service expose Grafana on loopback port 3000. All pods were ready after VM restart.
- Grafana data source health passed. TraceQL found trace a5a6a90eb7a592758f37dd25564a9827 from a synthetic missing device. Grafana Explore rendered GET /api/display (404, 73.07 ms) with a PostgreSQL SELECT child (462.42 microseconds). One post-startup memory sample showed Grafana 260 MiB, Tempo 24 MiB and gateway 24 MiB. Retention expiry and sustained load remain untested.
- Owner verified the local trace in Explore. Step 10 checkpoints are 646f0305 in terminus-source and fa62190 in observability.
- Step 11 deployed Prometheus v3.17.0 (chart 31.3.4) on local k3s using a 2 GiB volume, 3d retention and 1GB block threshold. The gateway now sends trace-derived counters and duration histograms over OTLP/HTTP every 15s. The installed span_metrics connector is alpha. These metrics cover filtered spans only.
- Grafana provisions Terminus · Application Overview from dashboards/terminus-overview.json. Verified both data sources, 14 PromQL queries and all 12 panels, including the two Tempo tables. Five synthetic unknown-device requests raised both HTTP 404 and PG SELECT counters and both histogram counts from 1 to 6. A spot check showed Prometheus 41 MiB and 6m CPU, node memory 37%. No sustained load test performed.
- The owner authorized continuing through Kubernetes monitoring in local development. Steps 12–17 use localhost/terminus:0.90.0-otel17-669b7184b66b for web and worker on terminus-dev. Both containers are ready. The deployment was patched locally and a chart upgrade could overwrite it. The sibling observability README records settings and rollback.
- Step 12 enabled Redis client instrumentation for Valkey with statement omission, bounded operation names and no standalone polling spans. A read-only PING returned PONG and produced PING and PIPELINED client spans in a synthetic trace.
- Step 13 enabled Sidekiq producer and consumer spans. Initially, suppressed poller work overwrote delayed-job context. Preserving the original traceparent fixed missing processing spans. The extended smoke test passed and five worker events matched Tempo span IDs after rollout.
- Step 14 verified HTTP.rb GET spans nested with database activity in a real worker trace. Propagation is limited to job payloads. Offline tests checked header isolation and redaction of private markers.
- Step 15 added terminus_operations_total independently of trace sampling. Prometheus reported five completed attempts and one synthetic /api/display 4xx after rollout. Unmarked health checks remain excluded. GET /up returned 200.
- Step 16 deployed Loki 3.6.7 locally with a 2 GiB claim and 48h retention. Only selected operation events are shipped. Grafana resolved a synthetic web event to its server span and PostgreSQL child after batching. Older logs may outlive Tempo traces.
- Step 17 deployed a separate single-node Collector using kubeletstats and k8s_cluster with read-only RBAC and TLS verification. Grafana rendered Terminus · Application and Kubernetes without panel errors. All ten PromQL queries and the Loki panel returned data. Node readiness was 1 and unready containers in both monitored namespaces totaled 0. Observability assets are in the sibling repository.
- Step 18 approved and deployed locally. Web and worker run localhost/terminus:0.90.0-otel18-02c3c7450c94. Grafana revision 4 adds Terminus · Feature Traces (uid terminus-features) alongside the original dashboards. Filters cover feature, method and response class. Each trace follows a single request and its descendants. Redirects can lead to separate requests.
- The route allowlist covers 98 web method/path pairs and seven existing API reads. All 107 offline Rack cases passed including PUT and DELETE form overrides. Private-marker and numeric ID checks passed. Login, query strings, unknown paths and API writes remain excluded. Both containers were ready and /up returned 200.
- Verified nine unauthenticated page probes returned 302 and all appeared in Tempo under their features after batching. Browser verification of Devices, GET and 2xx found an earlier 39 ms request with two PostgreSQL SELECT spans and working Tempo links. No authenticated writes were performed. Live form workflows and bulk actions remain unverified.
- Step 19 verified two healthy ARM64 k3s nodes and the existing Helm deployment through a temporary SSM tunnel. No production changes. No recovery point confirmed. Plan an isolated release with independent storage and credentials. Keep original data for rollback and require explicit approval before cutover or scaling down the original.
- Step 20 checkpoint covers application telemetry on feature/otel-instrumentation in the public Las Pawmas fork and local platform configuration on main in private Las-Pawmas/observability. Offline smoke tests passed again, including all 107 route and form cases. No upstream publication.
- After detachment, verified draft [PR #1](https://github.com/Las-Pawmas/terminus-source/pull/1) within the standalone Las Pawmas repository from feature/otel-instrumentation into las-pawmas. Head 157351e2 covers nine files. GitHub reported no merge conflicts and zero checks. Leave the draft unmerged pending CI validation.
- Next, validate GitHub Actions CI for tests, dependency and image scans, then validate a versioned ARM64 artifact locally before considering AWS deployment.
- Assess sustained overhead and span volume before promotion. One synchronization trace contained 371 spans. CI, vulnerability scanning, retention expiry, authenticated display flows and multi-node operation remain unverified. No Home Assistant integration testing or production changes.

Before each instrumentation step, show the proposed commands or diff, explain the syntax, purpose, trade-offs and validation, then wait for explicit owner approval. After execution, review the evidence together before proposing the next step.

- Evaluate Ruby OpenTelemetry SDK and instrumentation compatibility.
- Identify compatible dependency versions.
- Create a feature/otel-instrumentation branch.
- Introduce automatic instrumentation first.
- Validate distributed tracing.
- Evaluate available application metrics and log correlation.
- Add custom spans and metrics where justified.
- Protect sensitive information and control telemetry cardinality.
- Build and test through the established CI pipeline.
- Deploy to development.
- Validate telemetry completeness, application functionality and performance overhead.

### Phase 07 — Continuous Delivery

Status: Not started.

- Establish automated development deployment.
- Implement controlled promotion of the same immutable artifact into production.
- Establish approval gates.
- Document rollback procedures.
- Evaluate Argo CD and GitOps when justified.
- Validate the complete software delivery lifecycle.

### Step 22 — AWS delivery plan

Planning only, 2026-12-30. The owner extended the existing private XML risk acceptance to the Step 21L image identified in .github/ci/SECURITY.md through the original cutoff of 2027-01-29 00:00 UTC. Four policy tests passed, including both IDs, expiry, alternate images and available fixes. Saved reports produced zero automatic blockers for both approved IDs and 31 for the baseline. Manual review of unrated findings remains open, including the default Psych gem. Hosted run 52850862926 for 66cd0c89 remained queued. No image publication or AWS change authorized.

1. Retire the inherited publisher first. The copy on main and any tag source revision can target ghcr.io/usetrmnl/terminus. Avoid main pushes and tags until that risk is resolved. Review a separate change to disable it on affected branches before release. Keep PR tests read-only. Require explicit release approval, a reviewed las-pawmas revision, pinned actions and package write permission only for publishing to the proposed ghcr.io/las-pawmas/terminus-source. Confirm package visibility, retention and costs first.
2. Build one linux/arm64 archive from the reviewed revision. Remove the build's live upstream Git dependency or pin the required metadata to the reviewed source. Preserve the archive across jobs. Record commit, archive checksum and image configuration ID. Verify the checksum before each use. Run tests, lockfile and final image scans with current data and review unrated findings. A different image ID requires fresh review if the XML finding persists. Do not rebuild to publish.
3. Validate that archive on Mac k3s with isolated data, web and worker health, migrations and trace, metric and log correlation. After publication approval, upload the same image under a version and commit tag. Record its registry manifest digest and verify the pulled ARM64 configuration ID and layers. Test the digest locally before AWS.
4. In the separate terminus repository, add a shared digest reference for all application containers including init and worker. Render and check the chart before deployment. Confirm private registry pull access if needed. Recheck us-west-2 capacity, storage, route and port ownership through SSM. After explicit approval stage an isolated release with dedicated database, Valkey, storage and secrets. Use a private ClusterIP and temporary access for validation. Keep the existing instance running until cutover.
5. Forward AWS telemetry privately over WireGuard to the Mac using bounded queues and distinct cluster and environment attributes. Verify a transaction in Tempo, correlated Loki logs, Prometheus metrics and Kubernetes health. Check egress and confirm a Mac outage does not block Terminus.
6. Before cutover agree on data migration or a fresh start. Record original replicas, routing and storage. Obtain explicit approval before stopping old web and worker or moving the endpoint. Verify private access, device requests and telemetry. On failure stop new writers, restore original routing and replicas, verify health and reconcile any new data before retrying. Keep old storage intact.

### Step 22A — Retire inherited publishing

- Removed .github/workflows/docker.yml on feature/otel-instrumentation. The existing read-only CI workflow handles ARM64 builds and scans on the runner. CI can run automatically for the configured PR and branch events. It has no publishing job, registry login or package write permission. No registry publication or deployment occurred.
- GitHub listed only ci.yml as active during review. Both remote main and las-pawmas still contained the inherited publisher targeting ghcr.io/usetrmnl/terminus. This branch change does not protect other refs. Avoid main pushes and tagging old revisions. Before updating main, review a separate removal on that branch and verify the workflow state. Verify las-pawmas after an approved merge.
- Four policy tests, shell syntax checks, actionlint and whitespace checks passed. Step 22B remains pending. Preserve the exact scanned archive and validate its identity across jobs before adding a separately authorized publisher.

### Step 22B — ARM64 candidate validation

- Local workflow changes use the checked-out Git revision, base version 0.90.0 and Linux ARM64 labels. Removed the live upstream history fetch. CI records the archive SHA-256 and configuration ID, checks the Trivy report identity and verifies the bytes again before retaining a review artifact for three days. Blocked scans stay red. No registry publisher or deployment.
- Local development VM built a test-only ARM64 image with a synthetic all-ones revision. The nerdctl archive matched its checksum before and after scanning. Trivy matched the configuration ID and reported 1270 findings including the unaccepted libxml2 blocker. A different image report failed verification. Eight offline tests, actionlint and shell syntax checks passed. Hosted BuildKit export and Actions artifact retention remain unverified.
- Hanami read the correct embedded settings but invoked Git twice without repository metadata. Its commit helper still targets upstream. Resolve this before publishing the workflow. No exception applies to this test build.

### Step 22B — Standalone repository identity

- The owner requested independence from the original repository. Removed the local upstream remote after preserving its two tips in local archive refs. Only Las Pawmas origin remains. Existing history, licensing, creator credits and unrelated device firmware integrations remain intact. Earlier fork and remote entries record historical state.
- Replaced shell Git lookups with embedded version and revision settings. The footer links full revisions to Las Pawmas and local builds to the repository. Updated source, documentation, feed and setup references. Screen tests use the checked-in fixture. Optional Compose uses a local build. Avoid the legacy scripts on other branches until those branches have been reviewed and updated.
- Rebuilt the ARM64 test image with a synthetic revision. Hanami loaded version 0.90.0 and the expected revision without Git errors or a .git directory. Targeted RSpec passed 127 examples and telemetry passed 107 route/form cases. Verified archive checksum and scan identity. The cached rescan retained 1270 findings with one blocker. This build has no XML exception. Hosted workflow, Compose runtime and actual release remain unverified.

### Step 22C — GitHub Container Registry readiness

- Proposed private destination `ghcr.io/las-pawmas/terminus-source`. No registry writes or permission changes. GitHub's [billing documentation](https://docs.github.com/en/billing/concepts/product-billing/github-packages) currently lists GHCR storage and bandwidth as free. Review Actions usage and AWS networking separately.
- Run 52859599664 for draft PR 1 had three queued jobs and zero artifacts. GitHub reported degraded Actions performance. The public repository defaults to main, workflow permissions default to read, las-pawmas is unprotected and no deployment environments were listed. Both main and las-pawmas still contain the inherited publisher. The package inventory request returned HTTP 403 for missing read:packages. Visibility, existence and package write access remain unverified.
- Added a publication checklist and checked the OCI source label during archive recording and verification. Four artifact tests and five policy tests passed. The local synthetic ARM64 archive passed identity and checksum verification only. It remains ineligible for publication. Review the inherited workflow removal and release controls before enabling GHCR writes.

### Step 22C — Branch cleanup and release access

- Removed only the inherited publisher from main (32263112) and las-pawmas (8c37f6ae) in an atomic push to Las Pawmas. GitHub confirmed both files removed. No tags were created or modified. Earlier revisions can still contain that workflow, so do not tag historical commits.
- Created and verified the ghcr-release GitHub environment with a single branch policy for las-pawmas, required reviewer bhineline and self-review disabled. The owner subsequently approved self-review. No repository-wide write permissions granted. The environment does not itself grant package access or protect jobs that omit it.
- Keep all PR jobs read-only. Reserve packages write access for a separately reviewed publishing job using the protected environment. No merge, registry publication or AWS deployment.

- Verified that ghcr-release now allows self-review while retaining bhineline as the sole required reviewer and las-pawmas as the only permitted branch. Existing administrator bypass remains enabled. GitHub CLI read:packages authorization succeeded and no terminus-source package was visible. No image was published.

### Step 22D — Controlled GHCR workflow

- Implemented locally on the feature branch. The publish job depends on application, dependency and image checks in the same Las Pawmas release push. It uses ghcr-release approval, the artifact ID and build checksum, fresh scans, restricted job permissions and a temporary login. It verifies package visibility, current branch revision, tag availability, pushed digest, configuration ID and remote layer integrity. No latest tag, rebuild or deployment.
- Actionlint passed. Four archive tests, five policy tests and six simulated publishing tests passed. Checksum-verified crane 0.22.1 validated the local synthetic ARM64 archive offline. No registry write was tested. The previous hosted run 52860469177 was queued when checked. A real release still needs successful hosted checks, review of the exact candidate, local k3s validation and explicit approval. Verify first-package creation permissions and digest pull before AWS use.

### Step 22E — Hosted CI review and local checks

- GitHub run 52862535811 for draft PR 1 at 91891647 remained queued with no assigned runners or artifacts during the reported Actions delay. No hosted test result yet.
- Built a local ARM64 archive from 91891647 using BuildKit. Archive SHA-256 f24063bcae48dc9162236ce065c4207616105443a8b00c05360480c45571d0bf matched after scanning. Image ID sha256:ae598b7a436cebbd8f85f7715be0f131a72bfe81319968aa7a2ebee70dc0e669 has no exception. The source scan had three medium findings. The image had 1270 findings including 229 unrated and one blocker, CVE-2026-6653 in libxml2 with no listed fix. This local feature image cannot be promoted.
- The local CI lint command found three issues in the smoke test. Parenthesized the Rack call and asserted that both synthetic client spans record. Lint then passed, as did the 107 telemetry cases, 127 targeted RSpec examples and 15 offline CI tests. Full hosted validation remains outstanding.
- A policy edit in a new commit changes the embedded revision and therefore the next image ID. An exception for a previous image cannot unblock a new build. Prefer a patched base or design a separately approved way to re-evaluate the retained archive without rebuilding. Do not broaden the existing exceptions.

### Step 22F — Independent review of retained images

- Split the ARM64 build and vulnerability scan into separate jobs. The build retains an unreviewed archive for three days. Rerun only the failed scan and its dependents to reuse the artifact ID and original checksum. The protected publisher still requires all checks and separate release approval.
- Added an owner-authored GitHub commit comment decision for the specific unpatched Debian libxml2 risk. Match the owner account ID, commit, tested revision, ARM64 image ID, archive checksum, exact package and UTC expiry. Check again after release approval. See .github/ci/SECURITY.md for the public comment and revocation procedure. No new acceptance granted.
- Actionlint and all 20 offline tests passed. Replayed the saved Step 22E report with simulated decisions. Missing, revoked and expired decisions blocked, while the exact matching test decision passed. The GitHub comment endpoint was readable. The real hosted rerun and GHCR publication remain untested. Includes the Step 22E smoke test fixes.

### Step 22G — PR cancellation and hosted CI failures

- Six older PR runs were superseded. GitHub confirmed newer work took priority for PR #1. Keep cancellation enabled. Run 52863464208 built and retained the ARM64 archive, but scanner downloads returned 404 and schema preparation failed on transaction_timeout.
- Corrected the Trivy asset names and selected PostgreSQL 18 in CI with a port and compatibility check. Verified both scanner checksums, loaded 27 tables on disposable PostgreSQL 18, and passed actionlint, shell syntax and 20 offline tests. Local dependency scan had three medium findings and no blockers.
- Verified the hosted archive against the build checksum before and after transfer. Retried with disk-backed temporary space after /tmp filled. The scan found 1,270 findings across 519 advisory IDs, including one blocking libxml2 finding (CVE-2026-6653) and 229 unrated findings requiring review.
- Pending approval to commit and push the fixes for hosted validation. Reassess the next candidate before promotion. No risk acceptance, publication or deployment.

### Step 22H — Hosted test services and runtime debugger

- Run 52996509578 on b0faf141 retained the ARM64 image. PostgreSQL 18 main failed its service assertion before RSpec. Create a dedicated 18/terminus cluster on the disposable runner and use its assigned port.
- Reproduced Trivy's repository type in a committed checkout. Accept it alongside filesystem with both lockfiles required. Real local checkout fixture reported zero blockers. All 21 offline CI tests and actionlint passed.
- The hosted scan blocked on two Ruby debug advisories and CVE-2026-6653. Ruby ships debug 1.11.1 outside Bundler. Remove it only in the final image stage and verify its absence. On an isolated copy of the Step 22E ARM64 image, removal passed bundle check and Hanami loading. A local filesystem rescan found one critical libxml2 finding, 165 high without reported fixes and 229 unrated. This is preliminary evidence from a different build and scanner database.
- Pending approval to commit and push. Verify PostgreSQL startup, RSpec and the rebuilt image in CI. Review remaining findings before promotion. No waiver or deployment.

### Step 22I — Image conversion compatibility and release review

- Run 53011493595 on f8c175e9 passed the dependency scan and ARM64 build. All 14 RSpec failures involved image metadata. Ubuntu's ImageMagick 6 reported RGB where the tests expected RGBA. The ARM64 image uses Debian ImageMagick 7.1.1-43 Q16 without HDRI.
- Configure CI to build the checksum-pinned upstream 7.1.1-43 release in runner temporary storage, verify Q16 and exercise PNG, JPEG and WebP. This matches the upstream version and pixel format, but Debian applies additional patches. No runtime or test assertions changed. Actionlint, shell syntax, archive checksum and 21 offline CI tests passed. Hosted compilation and RSpec remain pending.
- Local ARM64 testing used the committed source with a matching Gemfile.lock, cached development image, isolated PostgreSQL 18 and Valkey. All 21 converter examples passed. The first full suite had four Chromium timeouts under memory pressure and seven failures with outbound networking disabled.
- After freeing temporary memory and allowing outbound access with test services bound to loopback, the full rerun passed all 2,141 examples. Both conditions changed together, so their individual effects were not isolated.
- Hold publication. The retained image has one critical blocker, Debian libxml2 CVE-2026-6653, 130 high findings without listed fixes and 204 unrated findings. Review image processing and XML input paths. Trivy flagged the bundled Psych 5.3.1 while the local application bundle loads 5.5.5. Confirm actual runtime exposure and complete manual review before promotion. Earlier risk decisions apply only to their named images.

### Step 22J — Review of the retained PR image

- PR #1 head 69c6c48f, run 53014583071, tested merge bd3efb36886d39b95051eca735588dfcf397993c. All 2,141 tests passed. Artifact 18349898649 expires 2027-01-03 18:12:52 UTC. This PR image is ineligible for publication.
- Verified ARM64 image ID sha256:5ca7e2921fe74a1af66dca80dbd9944c626a96ca93a5e8dddc1c585238d43ce9 and archive SHA-256 89c3f871ae4184529a710f3e2be8135038de259348b89d06c2bf5a34bcea7acd against build records. Rescanned without running the image. Trivy 0.77.0 with the 2026-12-31 07:08 UTC database reproduced one critical, 130 high (51 advisories, no listed fixes) and 204 unrated (80 advisories). The earlier cached database gave different counts.
- [Debian](https://security-tracker.debian.org/tracker/CVE-2026-6653) lists the installed libxml2 as vulnerable. Image metadata extraction uses MiniMagick. The packaged policy restricts URL coders but does not establish XML decoder isolation. Reachability is unresolved. ImageMagick accounts for 135 unrated rows across five packages. The image contains both Psych 5.3.1 with three findings and locked 5.5.5. Verify the active versions and review remaining exposure.
- Keep the draft open. Recommend testing an ImageMagick format allowlist against upload, rendering and preview paths before any risk decision. Confirm private access and GHCR private creation permissions separately. Package lookup returned 404. Only a las-pawmas push can produce a publishable candidate. No risk acceptance, GitHub rerun, publication or deployment.

### Step 22K — Image format policy trial and registry readiness

- Tested 69c6c48f in a disposable ARM64 development container with PostgreSQL 18 and Valkey. The trial used MAGICK_CONFIGURE_PATH with delegates denied and coders denied by default. Allowed PNG, BMP, BMP3, JPEG, WEBP and MPR for read/write, XC, CANVAS and PATTERN for reading, and JSON for writing metadata. No runtime change applied.
- All 178 targeted uploader, screen, extension preview, middleware and browser examples passed. PNG, BMP3, JPEG and WebP round trips passed. ImageMagick rejected benign GIF and SVG samples renamed to PNG and denied GIF output. This narrows exposure but does not resolve libxml2 or prove every XML path is closed.
- Of the 204 unrated rows, 174 use Debian TEMP identifiers, 27 use CVE identifiers and three are Psych advisories. Keep manual review open, including the enabled decoders and YAML imports.
- GitHub lists bhineline as required reviewer and las-pawmas as the allowed release branch. No visible terminus-source container package. Organization private package creation remains unconfirmed. No test publication attempted.
- Recommend adding the tested policy to the image and CI, validating a rebuilt candidate and retaining image-specific risk review. No exception, merge, publication or deployment approved.

### Step 22L — ImageMagick restrictions in CI and runtime

- Set MAGICK_CONFIGURE_PATH for the shared image base and CI application tests. The image uses a root-owned copy outside the application tree. Debian's resource limits remain loaded. The shared format test runs at build time and before hosted RSpec.
- Built local ARM64 trial b92850db0c5bd4a723869c46b97c1e5aa0e8fc595e2a5a8ca9444512fc2344f0. Confirmed PNG, BMP3, JPEG and WebP round trips and explicit GIF and SVG denials as UID 1000. A control without the policy failed as expected on GIF input. The runtime bundle loaded Psych 5.5.5.
- Actionlint, shell syntax and all 21 CI tests passed. Seven source findings with zero blockers. Trivy 0.77.0 using the Step 22J refreshed database found identical package, version, advisory and severity counts across both images. CVE-2026-6653 remains the sole blocker. The 204 unrated rows still require review.
- The full local ARM64 development suite with the new policy passed all 2,141 examples using disposable PostgreSQL 18 and Valkey. Pending owner approval for commit and push to trigger hosted CI. No release exception, registry upload or deployment.

### Step 22M — Time-limited private release policy

- Run 53022583532 passed all 2,141 application tests and ImageMagick checks. The sole blocking finding was CVE-2026-6653.
- Owner approved a 30-day private ARM64 exception for the exact affected Debian libxml2 version without a listed fix. Expires 2027-01-30 00:00 UTC. Supersedes per-image acceptance and public comments. See .github/ci/SECURITY.md. Confirm actual private access manually.
- The final image checks the policy checksum and format restrictions as UID 1000. The scan verifies the policy label and path. Local trial built from the working tree with the previous commit as base revision, for testing only. Verified its archive and rescanned with Trivy. All 1,121 findings remained visible, one accepted critical and zero automated blockers. All 22 offline CI tests passed.
- Pending commit and push approval for hosted validation. Review the 204 unrated findings and private registry permissions before promotion. No merge, package publication or deployment authorized.

### Working Method

- Follow AGENTS.md.
- Work one step at a time.
- Explain the purpose and architectural implications of each step.
- Validate before proceeding.
- Update this plan as work progresses.
- Record significant architectural decisions.
- Obtain explicit approval before infrastructure changes, dependency installation, commits, pushes or deployments.
- Never publish anything to upstream without advance warning and explicit approval.
