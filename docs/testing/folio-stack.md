---
icon: lucide/flask-conical
---

# FOLIO integration test stack

The Module 1 integration tests run against a disposable, backend-only FOLIO/Eureka
stack. It is pinned to the stable **R1-2026 (Trillium)** release and must never be
confused with a developer's FOLIO instance or production.

Unit tests run without FOLIO and form the default CI tier:

```bash
uv run poe unittests
# or: uv run pytest -m "not integration"
```

The integration tests described below are opt-in and are skipped when
`FOLIO_TEST_BASE_URL` is unset; they never fall back to a developer or
production instance.

## Pinned baseline

| Component | Version / revision |
|---|---|
| `eureka-setup` | `v2.0.3` (`e8b08bf1f734a6e770e66aa3316751700bb9b635`) |
| `eureka-cli` | built from `eureka-setup/eureka-cli` `v2.0.3` |
| `platform-lsp` tag | `R1-2026-GA` (`0a70fd26e87f5e8cfb3e6b2bbff07c9610865ec5`) |
| Platform release | `R1-2026.27` |
| `app-platform-complete` | `3.3.6` |
| `app-platform-minimal` | `2.1.8` |
| PostgreSQL | `16.11` (eureka-cli v2.0.3 generated stack; FOLIO requires >=16) |
| Kafka | `4.1.1` |
| OpenSearch | `3.5.0` |
| `folio-kong` | `3.9.4` |
| `folio-keycloak` | `26.5.4` |
| `folio-module-sidecar` | `4.0.2` test-stack override (descriptor pins `4.0.0`) |
| `mgr-applications` | `4.0.1` |
| `mgr-tenants` | `4.0.0` |
| `mgr-tenant-entitlements` | `4.0.0` |

The machine-readable values live in
`dockerfiles/folio-test/versions.env`. The lifecycle scripts patch the generated
`config.combined.yaml` so that `lsp.url` points to the tagged `R1-2026-GA`
descriptor rather than the floating `snapshot` branch. They also disable the
generated UI (`deploy-ui: false`), set `application.gateway-hostname: localhost`,
remove deprecated MinIO services, map PostgreSQL to host port `5433`, and
override the incomplete `folio-module-sidecar:4.0.0` image with `4.0.2`
(`FOLIO_TEST_SIDECAR_VERSION`).

The `combined` profile still resolves individual module versions through the
FOLIO registry and application descriptors. When the stable baseline is recorded,
compare the resolved module list with the pinned baseline and treat drift as a
failure.

## Prerequisites

- Docker Engine or Docker Desktop with access to a **dedicated Docker
  daemon/context** for the test stack.
- At least 12 GB RAM available to the stack; 24 GB is recommended for reliable
  local and CI operation.
- A built `eureka-cli` from the pinned revision:

  ```bash
  git clone https://github.com/folio-org/eureka-setup
  git checkout v2.0.3
  cd eureka-cli
  go build -o eureka-cli .
  ```

- Ports `8000` (Kong proxy), `8001` (Kong admin), `5433` (PostgreSQL), `8080`
  (Keycloak), `8200` (Vault), `9092` (Kafka) and `9200` (OpenSearch) must be
  free. The `up` script refuses to start when another stack is bound to them.

`eureka-cli` hardcodes the Compose project name `eureka`, container names such
as `kong`/`postgres`, and volume names such as `eureka_postgres_data`. Two FOLIO
stacks therefore cannot coexist on one Docker daemon, and a test stack on the
developer daemon would reuse the developer's volumes. Use a dedicated Docker
daemon/context or a clean CI runner.

## Lifecycle

```bash
export FOLIO_EUREKA_CLI=/path/to/eureka-cli
./scripts/folio-test-stack-up.sh
source .folio-test/test-stack.env

# run integration tests
uv run pytest tests/integration -m integration

# stop containers and keep volumes
./scripts/folio-test-stack-down.sh

# remove containers and volumes
./scripts/folio-test-stack-down.sh --volumes

# full reset: down --volumes, then up
./scripts/folio-test-stack-reset.sh
```

`up` is idempotent: if the test stack is already running, it does not deploy a
second stack; it re-checks Kong and tenant login and rewrites the environment
file. It prints the exported variables and writes them to
`.folio-test/test-stack.env`:

```text
FOLIO_TEST_BASE_URL
FOLIO_TEST_TENANT
FOLIO_TEST_USERNAME
FOLIO_TEST_PASSWORD
```

The default values are the test-stack credentials from the upstream `combined`
profile (`diku` / `diku_admin` / `admin` on `http://localhost:8000`). They are
for the disposable stack only. Override them in the environment if needed.

Isolation state is kept under `.folio-test/`, including the isolated
`eureka-cli` home, the generated environment file, the resolved module list and a
volume-ownership marker. Do not commit this directory.

## Baseline seed

After the stack is running, seed the idempotent reference data the integration
tests expect:

```bash
source .folio-test/test-stack.env
uv run python scripts/seed_folio_baseline.py
```

Stable baseline keys:

| Record | Key / lookup |
|---|---|
| Fiscal year | code `FY2026` |
| Ledger | code `IBIS-LEDGER` |
| Fund | code `IBIS-FUND` |
| Budget | name `IBIS Test Budget FY2026` |
| Material type | name `IBIS Test Material` |
| Acquisition method | value `IBIS Test Purchase` |
| Location | code `IBIS-LOCATION` |
| Instance type | name `IBIS Test Instance Type` |
| Mode of issuance | name `IBIS Test Mode` |
| Statistical code | code `IBIS-STAT` |
| Identifier type | name `ISBN` |

The seed uses lookup-before-create, so running it twice returns the same IDs and
does not create duplicates. It only adds the test-only `IBIS` records; it does
not modify unrelated records.

## CI and trust boundary

- The full FOLIO stack is too large for standard GitHub-hosted runners. Unit
  tests run on normal CI; integration tests are opt-in and accept
  `FOLIO_TEST_BASE_URL`.
- Integration CI requires a larger hosted runner or a self-hosted runner with
  Docker and roughly 24 GB RAM. The runner choice and trust model must be
  decided before enabling integration CI.
- Do not attach a self-hosted runner to a public repository without an explicit
  trust model: fork/PR code can otherwise execute on your machine. Use protected
  workflows or a private runner environment.
- If `FOLIO_TEST_BASE_URL` is unset, `tests/integration/` is skipped; it never
  falls back to a developer instance.

## Integration test contract

The integration test suite uses the stack only through:

- `FOLIO_TEST_BASE_URL`, `FOLIO_TEST_TENANT`, `FOLIO_TEST_USERNAME`,
  `FOLIO_TEST_PASSWORD`
- the seeded baseline keys above
- `tests/integration/folio_api.py` for API-driven setup and assertions
- `scripts/seed_folio_baseline.py` before integration tests

Module 1 domain assertions belong in the integration test suite, not in this
stack description.
