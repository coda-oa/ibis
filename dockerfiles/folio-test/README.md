# FOLIO Integration Test Stack

Pinned baseline for the disposable FOLIO/Eureka stack used by IBIS integration
tests. This directory contains the reviewable stack contract; lifecycle scripts
live in `scripts/folio-test-stack-*.sh`. See `docs/testing/folio-stack.md` for the
operator workflow, environment variables, baseline keys and CI/trust constraints.

## Pinned baseline

The baseline is the stable FOLIO **R1-2026 (Trillium)** release:

- `eureka-setup` release `v2.0.3`
  (`https://github.com/folio-org/eureka-setup`, commit
  `e8b08bf1f734a6e770e66aa3316751700bb9b635`)
- `eureka-cli` from `eureka-setup/eureka-cli` `v2.0.3`
- FOLIO platform descriptor: `platform-lsp` tag `R1-2026-GA`
  (commit `0a70fd26e87f5e8cfb3e6b2bbff07c9610865ec5`), platform version
  `R1-2026.27`
- platform applications from that descriptor:
  - `app-platform-complete` `3.3.6`
  - `app-platform-minimal` `2.1.8`
- PostgreSQL: `postgres:16.11` (eureka-cli v2.0.3 generated value; FOLIO requires PostgreSQL >= 16)
- Kafka: `4.1.1`
- OpenSearch: `3.5.0`
- Eureka components:
  - `folio-kong` `3.9.4`
  - `folio-keycloak` `26.5.4`
  - `folio-module-sidecar` `4.0.2` test-stack override (descriptor pins `4.0.0`)
  - `mgr-applications` `4.0.1`
  - `mgr-tenants` `4.0.0`
  - `mgr-tenant-entitlements` `4.0.0`

## Configuration overrides

`eureka-cli/config.combined.yaml` at `v2.0.3` defaults to the floating
`platform-lsp` `snapshot` branch. The test stack must override `lsp.url` to the
tagged descriptor:

```yaml
lsp:
  url: https://raw.githubusercontent.com/folio-org/platform-lsp/refs/tags/R1-2026-GA/platform-descriptor.json
```

The `combined` profile resolves individual module versions through the FOLIO
registry and application descriptors. The application versions above are pinned
by the platform descriptor. A developer stack's SNAPSHOT `modules.json` must not
be used as the baseline for this stack.

The lifecycle scripts also disable the generated UI (`deploy-ui: false`), set
`application.gateway-hostname: localhost`, remove the deprecated MinIO services
(upstream images are unavailable), map PostgreSQL to host port `5433`, and
override the incomplete `folio-module-sidecar:4.0.0` image with `4.0.2`
(`FOLIO_TEST_SIDECAR_VERSION`).

## Obtaining `eureka-cli`

```bash
git clone https://github.com/folio-org/eureka-setup
git checkout v2.0.3
cd eureka-cli
go build -o eureka-cli .
```

Use the resulting binary as `FOLIO_EUREKA_CLI` in the lifecycle scripts. Do not
reuse an unversioned local build for CI.

Configuration starts from `eureka-cli/config.combined.yaml` at `v2.0.3`.
Test-stack state belongs in a dedicated working directory (`.folio-test/`) and
must not reuse `~/.eureka` or the developer instance's volumes.

## Profile and scope

- Start the `combined` backend profile, application `app-combined`.
- The Stripes UI is optional and not required for API-driven integration tests.
  If built for manual inspection, point `stripes-branch` at a matching stable
  tag; the UI is an operator aid, not part of the CI contract.
- Do not touch the developer FOLIO instance or production data.

## Ports

The test stack must use its own containers, network and volumes. Default local
ports to reserve:

| Component | Host port |
|---|---|
| Kong proxy | `8000` |
| Kong admin | `8001` |
| PostgreSQL | `5433` (5432 is used by IBIS local development) |
| Keycloak | `8080` (via `keycloak.eureka`; host mapping if needed) |
| Stripes UI (optional) | `3000` |

`up` must refuse to start when another FOLIO stack is bound to these ports.
Integration tests take `FOLIO_TEST_BASE_URL` from the started stack and never
default it to a developer instance.

## Isolation and reset

`eureka-cli` currently hardcodes Compose project name `eureka`, container
names (`kong`, `postgres`, …) and volume names (`eureka_postgres_data`, …).
Two FOLIO stacks therefore cannot coexist on one Docker daemon, and a test
stack on the developer daemon would reuse the developer's volumes. Run the
test stack against a dedicated Docker daemon/context (or a clean CI runner),
and do not share it with the developer stack.

The lifecycle scripts:

- isolate eureka-cli state under `.folio-test/home/.eureka/`;
- refuse to start when test ports, existing containers or existing `eureka_*`
  volumes belong to another stack;
- patch `lsp.url` to the pinned `R1-2026-GA` descriptor before deployment;
- **stop without deleting data:** `scripts/folio-test-stack-down.sh`;
- **reset all data:** `scripts/folio-test-stack-down.sh --volumes`, or
  `scripts/folio-test-stack-reset.sh` (down --volumes followed by up);
- write the exported `FOLIO_TEST_*` variables to `.folio-test/test-stack.env`
  and print them to stdout.

Running reset must leave no seeded records from a previous run.

## Resource requirements

- Docker Desktop/Engine with at least 12 GB available for the FOLIO/Eureka
  stack; the local developer setup used a 24 GB WSL VM to avoid OOM under load.
- The pinned `eureka-cli` v2.0.3 test stack uses Kafka `4.1.1` and OpenSearch `3.5.0`.
- GitHub-hosted standard runners are not sufficient for this stack. Integration
  CI requires a larger hosted runner or a self-hosted runner with Docker and
  enough memory.
- The stack waits for Kong and tenant login before tests run; startup takes
  several minutes.
