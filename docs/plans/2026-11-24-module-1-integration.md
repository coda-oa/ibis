# Module 1 Integration (Plan C)

**Status:** Ready for implementation  
**Goal:** Connect the Module 1 application from Plan B to the disposable FOLIO
test stack from Plan A, prove the end-to-end sync with real API-seeded data,
wire the integration CI tier, and finish operator documentation.

**Scope:** Integration only. This plan starts after Plan A (FOLIO test stack)
and Plan B Tasks 1–22 (plugin, importer, sync, dashboard) are green.

**Prerequisites**

- Plan A is complete: `scripts/folio-test-stack-up.sh`,
  `scripts/folio-test-stack-down.sh`, `tests/integration/folio_api.py`, and the
  baseline seed are available.
- Plan B Tasks 1–22 are complete and the unit suite is green without FOLIO.
- The integration stack is disposable and dedicated; never point
  `FOLIO_TEST_BASE_URL` at the developer or production instance.
- The runner has enough memory for the FOLIO stack; if GitHub-hosted runners
  are too small, use a dedicated self-hosted runner.

## Contract

- `FOLIO_TEST_BASE_URL` has no default. Without it, integration tests skip.
- Scenario data is created through the FOLIO API, not copied from a dev
  database.
- Plan A owns stack lifecycle and baseline reference data.
- Plan C owns the Module 1 assertions and the integration CI job.
- Tests use `@pytest.mark.integration`; the default unit run never touches
  FOLIO.

## Tasks

### Task C1: Add the end-to-end sync test

**Files:**
- Create: `tests/integration/test_folio_sync.py`
- Modify: `tests/integration/folio_api.py` only if Plan A's client lacks a
  helper needed for invoices or encumbrances.

**Step 1: Write the failing test**

Start with one paid invoice and one approved line without an invoice:

```python
from __future__ import annotations

import os
from decimal import Decimal
from pathlib import Path

import pytest

from config.actions.folio_adapter import build_resource_xml
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import sync_module1
from config.data.models import CostItem, CostPeriod, Invoice, Reservation, Source
from tests.integration.folio_api import FolioApi, unique

pytestmark = pytest.mark.integration


def test__sync__seeded_paid_order__imports_exact_costs():
    api = FolioApi()
    vendor = api.post(
        "/organizations/organizations",
        {"name": unique("Vendor"), "code": unique("V"), "isVendor": True},
    )
    material_type = api.get("/material-types", limit=1)["mtypes"][0]
    method = api.get("/orders/acquisition-methods", limit=1)["acquisitionMethods"][0]
    fund = api.get("/finance/funds", limit=1)["funds"][0]
    location = api.get("/locations", limit=1)["locations"][0]
    fiscal_year = api.get("/finance/fiscal-years", limit=1)["fiscalYears"][0]

    order = api.post(
        "/orders/composite-orders",
        {
            "poNumber": unique("PO"),
            "vendor": vendor["id"],
            "orderType": "One-Time",
            "approved": False,
            "workflowStatus": "Pending",
            "poLines": [
                {
                    "titleOrPackage": unique("Book"),
                    "orderFormat": "Physical Resource",
                    "acquisitionMethod": method["id"],
                    "isPackage": False,
                    "cost": {
                        "currency": "USD",
                        "listUnitPrice": 10.0,
                        "quantityPhysical": 1,
                        "quantityElectronic": 0,
                        "poLineEstimatedPrice": 10.0,
                    },
                    "physical": {
                        "materialType": material_type["id"],
                        "createInventory": "Instance, Holding, Item",
                    },
                    "locations": [
                        {
                            "locationId": location["id"],
                            "quantity": 1,
                            "quantityPhysical": 1,
                            "quantityElectronic": 0,
                        }
                    ],
                    "fundDistribution": [
                        {
                            "fundId": fund["id"],
                            "code": fund["code"],
                            "distributionType": "percentage",
                            "value": 100.0,
                        }
                    ],
                }
            ],
        },
    )
    line_id = order["poLines"][0]["id"]
    api.post(f"/orders/composite-orders/{order['id']}/approve", {})
    invoice = api.post(
        "/invoice/invoices",
        {
            "folioInvoiceNo": unique("INV"),
            "vendorId": vendor["id"],
            "currency": "USD",
            "invoiceDate": "2026-11-24T00:00:00.000+00:00",
            "status": "Open",
            "fiscalYearId": fiscal_year["id"],
        },
    )
    api.post(
        "/invoice/invoice-lines",
        {"invoiceId": invoice["id"], "poLineId": line_id, "total": 10.0, "subTotal": 10.0},
    )
    api.post(f"/invoice/invoices/{invoice['id']}/approve", {})
    api.post(f"/invoice/invoices/{invoice['id']}/pay", {"amount": 10.0, "currency": "USD"})

    settings = SyncSettings(
        folio_base_url=os.environ["FOLIO_TEST_BASE_URL"],
        folio_tenant=os.environ["FOLIO_TEST_TENANT"],
        folio_username=os.environ["FOLIO_TEST_USERNAME"],
        folio_password=os.environ["FOLIO_TEST_PASSWORD"],
        institution_name=os.environ["IBIS_TEST_INSTITUTION"],
        institution_name_type="full",
        institution_id_value="",
        institution_id_type="",
        source_name=unique("folio-test"),
        mapping_path=Path("config/ibis-mapping.yaml"),
        schema_path=Path("docs/xsd/opencost_ibis.xsd"),
    )
    summary = sync_module1(settings, builder=build_resource_xml)
    try:
        assert summary.status == "imported"
        assert summary.counts["resources"] == 1
        source = Source.objects.get(kind=Source.Kind.FOLIO, name=settings.source_name)
        item = CostItem.objects.get(period__resource__import_record__source=source)
        assert item.amount == Decimal("10.0")
        assert item.currency == "USD"
        assert item.cost_type == "one-off purchase"
        assert Invoice.objects.filter(import_record__source=source).count() == 1
        assert CostPeriod.objects.filter(resource__import_record__source=source).count() == 1
    finally:
        api.close()
```

Add a second test for reservations after the paid-invoice test is green:

- Approve a second line without an invoice or payment.
- Create an unreleased encumbrance through `/finance/transactions` with the
  exact payload required by the pinned FOLIO version.
- Run the sync against a new `source_name`.
- Assert `Reservation.amount`, `currency`, `cost_type`, and `fiscal_year_code`.
- Assert paid and reserved amounts are separate; do not add them together.

**Step 2: Run the test to verify it fails**

```bash
export FOLIO_TEST_BASE_URL=<printed-stack-url>
export FOLIO_TEST_TENANT=<tenant>
export FOLIO_TEST_USERNAME=<user>
export FOLIO_TEST_PASSWORD=<password>
export IBIS_TEST_INSTITUTION="Integration Library"
uv run pytest tests/integration/test_folio_sync.py -m integration -v
```

Expected: RED for the missing module/assertions; then GREEN after adjusting
only payload details required by the pinned FOLIO version.

**Step 3: Strengthen the assertions**

Do not weaken assertions to make the test pass. If FOLIO returns a different
shape, adapt the payload and the mapping, not the expected amount.

**Acceptance:** the test seeds its own data, runs the real plugin/importer/sync,
and asserts exact paid and reserved values with no double counting.

### Task C2: Add the integration CI job

**Files:**
- Modify: `.github/workflows/ci.yml`
- Create: `.github/workflows/integration.yml`

**Step 1: Split unit CI**

Change the unit test step to exclude integration:

```yaml
      - name: Run unit tests
        env:
          DATABASE_URL: postgres://ibis:ibis-password@localhost:5432/ibis
        run: uv run pytest -m "not integration"
```

**Step 2: Add the integration job**

Use the Plan A scripts and a disposable Postgres service:

```yaml
name: Integration

on:
  workflow_dispatch:
  schedule:
    - cron: "0 3 * * *"

permissions:
  contents: read

jobs:
  folio-sync:
    runs-on: [self-hosted, folio]
    services:
      postgres:
        image: postgres:17-alpine
        env:
          POSTGRES_USER: ibis
          POSTGRES_PASSWORD: ibis-password
          POSTGRES_DB: ibis
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U ibis"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
      - name: Install dependencies
        run: uv sync --frozen --group dev
      - name: Start FOLIO test stack
        run: ./scripts/folio-test-stack-up.sh
      - name: Run integration tests
        env:
          DATABASE_URL: postgres://ibis:ibis-password@localhost:5432/ibis
          FOLIO_TEST_BASE_URL: ${{ env.FOLIO_TEST_BASE_URL }}
          FOLIO_TEST_TENANT: ${{ env.FOLIO_TEST_TENANT }}
          FOLIO_TEST_USERNAME: ${{ env.FOLIO_TEST_USERNAME }}
          FOLIO_TEST_PASSWORD: ${{ env.FOLIO_TEST_PASSWORD }}
          IBIS_TEST_INSTITUTION: Integration Library
        run: uv run pytest tests/integration -m integration -v
      - name: Stop FOLIO test stack
        if: always()
        run: ./scripts/folio-test-stack-down.sh --volumes
```

`scripts/folio-test-stack-up.sh` must export the stack values to
`$GITHUB_ENV` when running in Actions, or the job must source a documented
environment file. Do not point the job at an external long-lived FOLIO
instance.

If no runner with sufficient memory is available, mark the job as manual and
run the same script locally; do not silently downgrade to a dev instance.

**Acceptance:** a clean integration run starts the stack, seeds baseline data,
runs the E2E test, and removes the stack even when the test fails.

### Task C3: Finish unit CI and operator documentation

**Files:**
- Modify: `README.md`
- Create: `docs/module-1-folio.md`
- Modify: `docs/production.md`
- Modify: `zensical.toml`

**Step 1: Document the application**

Add the environment variables, first sync, mapping file, paid/reserved
semantics, and troubleshooting. Keep the Plan A stack instructions separate;
link to `docs/testing/folio-stack.md` instead of duplicating stack internals.

**Step 2: Document integration**

State clearly:

- unit tests never touch FOLIO;
- integration tests are opt-in and require Plan A;
- the stack is disposable and never a dev/prod instance;
- the exact command to run the integration tier.

**Step 3: Build docs**

```bash
uv run zensical build --clean
```

**Acceptance:** docs build succeeds; a new developer can configure Module 1
and run the unit tier without FOLIO, then start the Plan A stack for the
integration tier.

### Task C4: Final acceptance

Run, in order:

```bash
# Plan B unit suite
uv run pytest -m "not integration"

# Plan A stack
./scripts/folio-test-stack-up.sh
export FOLIO_TEST_BASE_URL=<printed-url>
export FOLIO_TEST_TENANT=<tenant>
export FOLIO_TEST_USERNAME=<user>
export FOLIO_TEST_PASSWORD=<password>
export IBIS_TEST_INSTITUTION="Integration Library"

# Plan C end-to-end
uv run pytest tests/integration -m integration -v

# Teardown
./scripts/folio-test-stack-down.sh --volumes

# Docs
uv run zensical build --clean
```

**Acceptance criteria**

- Unit tests pass with no FOLIO instance running.
- Integration tests pass against a freshly created Plan A stack.
- Paid and reserved values are asserted exactly; no double counting.
- Stack teardown removes containers and test data.
- No developer or production FOLIO instance is contacted.
- CI reflects the same two tiers.

## Handoff back to Plan B/Plan A

If a test exposes a mapping or importer bug, fix it in Plan B with a unit test;
do not patch the integration test around it. If the stack cannot provide
required reference data, add it to Plan A's baseline seed; do not hardcode
FOLIO IDs in Plan C.
