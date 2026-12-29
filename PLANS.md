## Las Pawmas — Implementation Roadmap

Maintain this document as the living implementation plan. Record completed steps, decisions, validation results, blockers and next actions as the project progresses.

Do not mark work complete without validation.

### Phase 01 — Source Control

Status: In progress.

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

Decision and validation:
- Use Codex as the primary engineering workspace. Keep approved architecture in GOALS.md and track proposals and progress here.
- At documentation review, local las-pawmas, tag 0.90.0 and the local origin/las-pawmas reference all pointed to 2d39da92. All three documents were untracked.

Remaining:
- Verify the documentation commit on origin/las-pawmas before starting the assessment.
- Perform a read-only source code architecture assessment.

Source code assessment should identify:
- Application directory structure.
- Ruby version, frameworks and dependencies.
- Application initialization and entry points.
- HTTP request lifecycle.
- Database and cache interactions.
- Background processing.
- Existing logging, metrics and tracing.
- Build, test and container packaging processes.
- Existing GitHub Actions workflows.
- Potential OpenTelemetry instrumentation points and compatibility limitations.

### Phase 02 — Baseline Build

Status: Not started.

- Review upstream build instructions and existing container definitions.
- Identify required development tools and dependencies.
- Confirm target CPU architecture and container platform compatibility.
- Build an unmodified Terminus 0.90.0 container locally.
- Execute available tests.
- Validate application startup and basic functionality.
- Document the reproducible build process.

Do not introduce application instrumentation during this phase.

### Phase 03 — Continuous Integration

Status: Not started.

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

Status: Not started.

- Evaluate OpenTelemetry Collector deployment architecture.
- Establish shared observability configuration.
- Create a Grafana Cloud Free account with owner approval.
- Configure secure OTLP export.
- Collect Kubernetes, container and host telemetry.
- Validate telemetry ingestion.
- Establish resource consumption and telemetry volume baselines.
- Ensure free-tier limits are respected.

### Phase 06 — Application Instrumentation

Status: Not started.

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

### Working Method

- Follow AGENTS.md.
- Work one step at a time.
- Explain the purpose and architectural implications of each step.
- Validate before proceeding.
- Update this plan as work progresses.
- Record significant architectural decisions.
- Obtain explicit approval before infrastructure changes, dependency installation, commits, pushes or deployments.
- Never publish anything to upstream without advance warning and explicit approval.
