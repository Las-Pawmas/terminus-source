## Las Pawmas — Terminus Engineering Initiative

### Purpose

Las Pawmas is a personal, hands-on platform engineering and software delivery learning environment. Its owner is an experienced UNIX systems engineer, technology executive and observability practitioner who is learning modern cloud-native application development and delivery practices.

The objective is not simply to customize Terminus. It is to establish a repeatable, secure and observable software delivery lifecycle that demonstrates modern platform engineering principles.

### Current Architecture

- AWS region: us-west-2.
- Infrastructure provisioned through Terraform and HCP Terraform.
- Two-node k3s cluster on EC2 with an ARM64 control plane and worker.
- Private hybrid connectivity between AWS and the home network using WireGuard.
- AWS Systems Manager for administrative host access.
- Existing production Terminus deployment running version 0.90.0.
- PostgreSQL and Valkey supporting Terminus.
- Traefik providing ingress.
- No direct public application exposure.

### Repository Architecture

The Las Pawmas GitHub organization contains:

- cloud-foundation: Terraform-managed AWS infrastructure.
- terminus: Kubernetes deployment manifests.
- terminus-source: Fork of the upstream Terminus application source code.
- observability: Shared configuration for the local OpenTelemetry gateway, Tempo trace storage, Prometheus metrics, Loki operation logs, Kubernetes infrastructure monitoring, Grafana OSS and provisioned dashboards. External export requires separate approval.

### Development Architecture

- Run development on the owner's Mac in a dedicated Linux ARM64 Lima VM with k3s and containerd. Use BuildKit with the upstream Dockerfile without Docker Engine or Compose.
- Keep local storage, credentials and cluster access independent of AWS production. Use synthetic data during baseline validation.

### Primary Objectives

1. Establish a maintainable fork of Terminus while preserving the ability to incorporate upstream releases.
2. Build reproducible, immutable application container images from source.
3. Implement continuous integration using GitHub Actions.
4. Incorporate automated testing, dependency scanning and container vulnerability scanning.
5. Publish versioned container images to GitHub Container Registry.
6. Establish isolated development and production application environments.
7. Instrument Terminus using vendor-neutral OpenTelemetry.
8. Collect application and infrastructure logs, metrics and distributed traces.
9. Use the upstream OpenTelemetry Collector with local Tempo and Grafana OSS for development. Plan to receive AWS telemetry on the Mac over WireGuard, keeping application availability independent of the monitoring stack.
10. Implement continuous delivery and controlled artifact promotion.
11. Explore GitOps as a future evolution of the delivery platform.

### Observability Objectives

- Understand the Terminus application architecture and request lifecycle.
- Instrument inbound HTTP requests.
- Observe PostgreSQL and Valkey interactions where supported.
- Observe the custom extension's direct Home Assistant REST polls. Keep its long-lived token, authorization headers and response bodies out of telemetry.
- Distinguish successful retrieval, source measurement freshness where available, stale data reuse, screen generation and display check-ins.
- Establish an uninstrumented baseline before adding OpenTelemetry. Start with automatic tracing, correlate structured logs, and add application metrics and spans for outcomes that automatic instrumentation misses.
- Understand background processing and screen rendering performance.
- Collect infrastructure and Kubernetes telemetry.
- Correlate logs, metrics and traces where supported.
- Prefer automatic instrumentation before custom instrumentation.
- Avoid proprietary instrumentation dependencies.

### Constraints

- Preserve the existing production Terminus deployment.
- Minimize changes to upstream application source code.
- Maintain compatibility with future upstream releases.
- Never publish contributions to the original upstream repository without advance warning and explicit owner approval.
- Avoid additional recurring expenses without explicit approval.
- Maintain private connectivity and avoid unnecessary public endpoints.
- Never commit secrets or private environment configuration.
- Follow the engineering policies in AGENTS.md.

### Success Criteria

The project is successful when an application change can be developed, tested, scanned, built, published, deployed into development, observed and subsequently promoted into production through a controlled and repeatable process.

The owner should understand the purpose and architectural implications of every major capability introduced.
