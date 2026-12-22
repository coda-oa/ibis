# FOLIO Integration Test Stack (Plan A)

**Status:** Done — A1–A5 implemented; fresh R1-2026 backend stack verified by Plan C C6 (integration suite green, teardown clean).
**Test-stack overrides:** `eureka-cli` v2.0.3 defaults are aligned in `versions.env`: PostgreSQL `16.11`, Kafka `4.1.1`, OpenSearch `3.5.0`; the scripts disable the generated UI, set `gateway-hostname: localhost`, remove deprecated MinIO services, map PostgreSQL to host port `5433`, and override the incomplete sidecar `4.0.0` image with `4.0.2`.
**Goal:** Provide a reproducible, disposable FOLIO/Eureka stack for IBIS
integration tests, including tenant bootstrap, baseline reference data, and a
generic API client.

**Scope:** Test infrastructure only. This plan does not implement the FOLIO
plugin, the portal importer, the dashboard, or the Module 1 end-to-end
assertions. Those belong to Plan B and Plan C.

**Non-goals**

- Do not touch the developer FOLIO instance or any production instance.
- Do not add Module 1 domain assertions here; Plan C owns those.
- Do not wire the nightly integration workflow here; Plan C owns CI.
- Do not require the Stripes UI for API-driven tests. A backend-only stack is
  sufficient; keep the UI optional.

## Contract with Plan C

Plan A must provide a stable local contract:

- `scripts/folio-test-stack-up.sh` starts a fresh stack and waits until Kong
  and the tenant are ready.
- `scripts/folio-test-stack-down.sh [--volumes]` stops the stack; `--volumes`
  removes all test data.
- `scripts/folio-test-stack-reset.sh` resets the stack to a clean state.
- `FOLIO_TEST_BASE_URL` has no default and points at the dedicated test stack.
- `FOLIO_TEST_TENANT`, `FOLIO_TEST_USERNAME`, and `FOLIO_TEST_PASSWORD` are
  provided by the stack bootstrap, not shared with the dev instance.
- `tests/integration/folio_api.py` exposes a generic authenticated HTTP client
  with `get`, `post`, and `put`.
- `scripts/seed_folio_baseline.py` creates baseline reference data
  idempotently, including the `ISBN` identifier type. Plan C may request a
  stable VAT adjustment reference; if so, Plan A exposes its lookup key.
- A stack smoke test proves login and one read request work before Plan C runs.

## Preconditions

- Docker Desktop/Engine is running with enough memory. The current local setup
  needs about 24 GB for the WSL VM; GitHub-hosted runners may not be sufficient.
  Plan C decides whether integration CI uses a self-hosted runner.
- Ports for Kong, PostgreSQL, and Keycloak are free. Do not run the developer
  FOLIO stack and the integration stack against the same ports.
- `eureka-cli` is available through `FOLIO_EUREKA_CLI` or a documented local
  checkout. Pin its version in `dockerfiles/folio-test/versions.env`.
- The stack is always created from scratch. Existing dev data is never used.

## Decisions

- **Fresh stack per integration run**, not against a long-lived dev instance.
- **Pinned inputs:** eureka-setup/eureka-cli revision and all FOLIO image tags
  are recorded in `dockerfiles/folio-test/versions.env`.
- **Dedicated lifecycle scripts:** start, stop, reset; no manual `docker`
  commands in Plan C.
- **Backend-only by default:** only modules needed for orders, invoices,
  finance, organizations, inventory, login, and tenant setup.
- **API-first baseline:** all reference data used by tests is created through
  the FOLIO API, not by importing a database dump.
- **Unique identifiers:** every seeded record uses a run-specific suffix so
  reruns cannot collide.

## Tasks

### Task A1: Pin the test stack

**Files:**
- Create: `dockerfiles/folio-test/versions.env`
- Create: `dockerfiles/folio-test/README.md`

**Step 1: Record pinned versions**

Create `versions.env` with explicit, reviewed values:

```bash
FOLIO_EUREKA_SETUP_REV=<pinned-git-revision>
FOLIO_EUREKA_CLI_VERSION=<pinned-version>
FOLIO_MODULE_RELEASE=<pinned-FOLIO-release>
FOLIO_POSTGRES_VERSION=16.11
FOLIO_KEYCLOAK_VERSION=<pinned-version>
FOLIO_KONG_VERSION=<pinned-version>
```

The exact values must come from the stack that passed the local smoke test.
Do not use floating `latest` tags or SNAPSHOT module versions for the
integration stack. Pin the stable FOLIO release (R1-2026 / `R1-2026-GA`) and
override `config.combined.yaml`'s `lsp.url` away from the floating `snapshot`
branch. Because the CLI still resolves module versions through the registry and
application descriptors, capture the resolved module list on the first stable
smoke run and make the bootstrap fail on drift.

**Step 2: Document the stack contract**

`README.md` must state:

- how to obtain/install `eureka-cli`;
- which profile/modules are started;
- which ports are used;
- how the stack is isolated from the developer stack;
- how to reset all data;
- the resource requirements and the CI runner requirement.

**Acceptance:** a reviewer can reproduce the same stable release stack from a
clean checkout using only these files and the documented environment variables;
the stable stack smoke test has passed and its resolved module versions are
recorded.

### Task A2: Add lifecycle scripts

**Files:**
- Create: `scripts/folio-test-stack-up.sh`
- Create: `scripts/folio-test-stack-down.sh`
- Create: `scripts/folio-test-stack-reset.sh`

**Step 1: Implement `up`**

The script must:

- fail loudly when `FOLIO_EUREKA_CLI` is missing;
- refuse to run if a developer FOLIO stack is already bound to the test ports;
- start the pinned backend stack;
- wait for Kong health and tenant login;
- print the exported environment variables for the caller.

Use `set -euo pipefail` and a temporary state directory under `.folio-test/`.
Do not hardcode Linda's Windows paths.

**Step 2: Implement `down` and `reset`**

- `down` stops containers but keeps volumes by default.
- `down --volumes` removes the test volumes and all seeded data.
- `reset` is `down --volumes` followed by `up`.

**Step 3: Make the scripts idempotent**

Running `up` twice must not create a second stack or duplicate baseline data.
Running `reset` twice must leave a clean, usable stack.

**Acceptance:** from a clean machine on a dedicated Docker daemon, `up` reaches
a login-capable stack; `down --volumes` removes it; `reset` leaves no residual
test data. The first `up` run records the resolved module versions for the
stable R1-2026 baseline.

### Task A3: Add the FOLIO integration API client and stack smoke test

**Files:**
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/conftest.py`
- Create: `tests/integration/folio_api.py`
- Create: `tests/integration/test_folio_stack.py`

**Step 1: Add the opt-in guard**

```python
import os

import pytest


def pytest_collection_modifyitems(config, items):
    if os.environ.get("FOLIO_TEST_BASE_URL"):
        return
    skip = pytest.mark.skip(reason="FOLIO_TEST_BASE_URL is not set")
    for item in items:
        if "tests/integration" in str(item.fspath):
            item.add_marker(skip)
```

**Step 2: Add the generic client**

`tests/integration/folio_api.py`:

```python
from __future__ import annotations

import os
import uuid

import httpx


def base_url() -> str:
    return os.environ["FOLIO_TEST_BASE_URL"].rstrip("/")


def tenant() -> str:
    return os.environ["FOLIO_TEST_TENANT"]


def credentials() -> tuple[str, str]:
    return (
        os.environ["FOLIO_TEST_USERNAME"],
        os.environ["FOLIO_TEST_PASSWORD"],
    )


class FolioApi:
    def __init__(self) -> None:
        self.client = httpx.Client(base_url=base_url(), timeout=60.0)
        response = self.client.post(
            "/authn/login",
            json={"username": credentials()[0], "password": credentials()[1]},
            headers={"x-okapi-tenant": tenant()},
        )
        response.raise_for_status()
        self.token = response.json()["okapiToken"]

    def headers(self) -> dict[str, str]:
        return {
            "x-okapi-tenant": tenant(),
            "Authorization": f"Bearer {self.token}",
        }

    def get(self, path: str, **params) -> dict:
        response = self.client.get(path, params=params, headers=self.headers())
        response.raise_for_status()
        return response.json()

    def post(self, path: str, payload: dict) -> dict:
        response = self.client.post(path, json=payload, headers=self.headers())
        response.raise_for_status()
        return response.json() if response.content else {}

    def put(self, path: str, payload: dict) -> dict:
        response = self.client.put(path, json=payload, headers=self.headers())
        response.raise_for_status()
        return response.json() if response.content else {}

    def close(self) -> None:
        self.client.close()


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"
```

**Step 3: Add the stack smoke test**

```python
import pytest

from tests.integration.folio_api import FolioApi

pytestmark = pytest.mark.integration


def test__stack__login_and_read_order_lines():
    api = FolioApi()
    try:
        payload = api.get("/orders/order-lines", limit=1)
        assert "poLines" in payload
    finally:
        api.close()
```

**Acceptance:** without `FOLIO_TEST_BASE_URL` the test is skipped; with the
Plan A stack it passes without writing data.

### Task A4: Seed baseline reference data

**Files:**
- Create: `scripts/seed_folio_baseline.py`
- Create: `tests/integration/test_folio_baseline.py`

**Step 1: Define the baseline**

The seed must create or verify:

- fiscal year;
- ledger;
- fund and budget;
- material type;
- acquisition method;
- location;
- instance type;
- mode of issuance;
- statistical code;
- identifier type `ISBN` (required by Plan C's publication test).

Plan C may also request an invoice adjustment configuration for its VAT test.
If Plan C cannot create that adjustment through the pinned FOLIO API, add a
stable VAT adjustment reference record here and expose its lookup key in the
Plan A handoff. Do not hardcode FOLIO UUIDs in Plan C.

Use stable, test-only identifiers and values. Do not modify existing records
from another run.

**Step 2: Make the seed idempotent**

Use a deterministic lookup key before creating each record. Re-running the
script must not create duplicates.

**Step 3: Prove the baseline through the API**

The integration smoke test must read back each seeded record and assert its
identifier. This is a contract test for Plan C; it does not sync IBIS data.

**Acceptance:** a fresh stack plus `seed_folio_baseline.py` yields exactly the
baseline records Plan C expects, including the `ISBN` identifier type, and a
second run is a no-op.

### Task A5: Document and hand off

**Files:**
- Modify: `dockerfiles/folio-test/README.md`
- Create: `docs/testing/folio-stack.md` (or extend `docs/production.md` if the
  project prefers one operations page)

**Step 1: Document the workflow**

Include:

```bash
./scripts/folio-test-stack-up.sh
export FOLIO_TEST_BASE_URL=...
uv run pytest tests/integration/test_folio_stack.py -m integration
./scripts/folio-test-stack-down.sh --volumes
```

Document that the stack is disposable, backend-only by default, pinned, and
never the developer instance.

**Step 2: Write the Plan C handoff**

Record the exact environment variables and artifact paths Plan C may rely on.
Do not duplicate the Module 1 end-to-end assertions here.

**Acceptance:** Plan C can start and stop the stack using only this document
and the scripts, without reading Plan A's implementation.

## Verification

Run:

```bash
./scripts/folio-test-stack-up.sh
export FOLIO_TEST_BASE_URL=<printed-url>
uv run pytest tests/integration/test_folio_stack.py -m integration
./scripts/folio-test-stack-down.sh --volumes
```

Expected: smoke test passes; teardown leaves no test containers or data.
