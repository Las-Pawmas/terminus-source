# Las Pawmas Engineering Standards

## Repository governance
- This is the standalone Las Pawmas repository. Keep origin pointed at Las-Pawmas/terminus-source.
- Do not configure automatic synchronization or publication to the original project.
- las-pawmas is our customized release branch.
- Use feature/* branches for development.
- Never push, submit pull requests, open issues, or publish contributions to upstream without explicit owner approval and advance warning.

## Engineering principles
- Prefer open standards and open-source technologies.
- Minimize modifications to upstream application code.
- Favor immutable, reproducible, versioned container images.
- Pin dependencies and validate compatibility.
- Never modify running production containers directly.

## Security
- Never commit credentials, tokens, secrets or private environment configuration.
- Treat this repository as public.
- Apply least privilege.
- Include dependency and container vulnerability scanning in CI.

## Observability
- Use vendor-neutral OpenTelemetry instrumentation.
- Prefer automatic instrumentation before custom instrumentation.
- Support logs, metrics and traces where technically feasible.
- Avoid sensitive telemetry attributes and uncontrolled cardinality.
- Keep backend-specific configuration outside application code.

## Delivery
- Use GitHub Actions for CI.
- Build once and promote the same immutable artifact between environments.
- Keep Kubernetes deployment manifests in the separate terminus repository.
- Never deploy to production without explicit approval.
- Validate changes in development first.

## Project continuity
- Read GOALS.md and PLANS.md in full at the beginning of each new project session.
- Maintain PLANS.md as the living record of progress, decisions, validation results, blockers and outstanding work. Record the next step and mark work complete only after validation.
- Keep GOALS.md aligned with architectural decisions explicitly approved by the owner. Record proposals in PLANS.md until approved.

## Working with the repository owner
- Act as the owner's engineering partner and technical mentor. Explain how each technology works, why it fits and what trade-offs the decision involves.
- The owner is an experienced infrastructure engineer and observability practitioner, not a Ruby developer.
- Explain the purpose, syntax and architectural implications of proposed changes.
- Work one step at a time. Explain each step before taking it, then validate and explain the result before proceeding.
- Clearly disclose assumptions, risks and compatibility limitations.
- Obtain explicit owner approval before modifying infrastructure or application source code, installing dependencies, committing, pushing or deploying.
- Do not introduce paid services or additional infrastructure expenses without approval.
