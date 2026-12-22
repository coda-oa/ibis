# Module 1 Integration (Plan C)

**Status:** Done — C1–C3, C5, C6 green against a fresh R1-2026 stack; C4 deferred/blocked on the integration CI runner and trust decision.
**Goal:** Connect the Module 1 application from Plan B to the disposable FOLIO
test stack from Plan A, prove the end-to-end sync for openCost
`publication`/`contract` with real API-seeded data, wire the integration CI
tier, and finish operator documentation.

**Scope:** Integration only. This plan starts after Plan A (FOLIO test stack)
and Plan B Tasks 1–22 (plugin, importer, sync, dashboard) are green.

**Prerequisites**

- Plan A is complete: `scripts/folio-test-stack-up.sh`,
  `scripts/folio-test-stack-down.sh`, `tests/integration/folio_api.py`, and the
  baseline seed are available.
- Plan B Tasks 1–22 are complete and the unit suite is green without FOLIO.
- Plan B writes `publication`/`contract` XML against
  `docs/xsd/opencost_ibis.xsd`.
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
- Integration tests assert the public seams from Plan B:
  `build_module1_xml`, `sync_module1`, `import_module1_xml`, and the normalized
  portal models.

## Expected portal projection

Plan C asserts against the normalized Plan B models:

- `Publication`, `Contract`, `Institution`
- `PublicationIdentifier`, `ContractIdentifier`
- `Invoice`, `InvoiceGroup`
- `AmountPaid`
- `PartOfContract`

It does **not** use `Resource`, `CostPeriod`, `CostItem`, or `Reservation`.

## Cost semantics

- Publication item purchase: `AmountPaid.cost_type = "other"`.
- Subscription/read licence: `AmountPaid.cost_type = "read"`.
- Service or lump-sum agreement: `AmountPaid.cost_type = "service fee"`.
- VAT is a separate `AmountPaid.vat` value, not a second cost row.
- `AmountPaid.amount` is net; `Invoice.amount_invoice` is gross.
- Unreleased encumbrances are warnings, not rows.

---

## Task C1: Add the end-to-end publication test

**Files:**
- Create: `tests/integration/test_module1_publication.py`
- Modify: `tests/integration/folio_api.py` only if Plan A's client lacks a
  needed helper (for example `put` or invoice adjustments).

Plan A's baseline seed must provide the FOLIO `ISBN` identifier type. If it
does not, add it to `scripts/seed_folio_baseline.py`; do not hardcode a FOLIO
UUID in Plan C.

**Step 1: Write the failing test**

The test seeds one one-time physical order, one paid invoice line, and a
temporary mapping file from the seeded material type to COAR `book`.

```python
from __future__ import annotations

import os
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from config.actions.folio_adapter import build_module1_xml
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import sync_module1
from config.data.models import (
    AmountPaid,
    Invoice,
    PortalSettings,
    Publication,
    Source,
)
from tests.integration.folio_api import FolioApi, unique

pytestmark = pytest.mark.integration


def test__sync__seeded_publication__imports_net_amount(tmp_path: Path):
    api = FolioApi()
    try:
        vendor = api.post(
            "/organizations/organizations",
            {"name": unique("Vendor"), "code": unique("V"), "isVendor": True},
        )
        material_type = api.get("/material-types", limit=1)["mtypes"][0]
        identifier_types = api.get("/identifier-types", limit=100)[
            "identifierTypes"
        ]
        isbn_type = next(
            item for item in identifier_types if item["name"].casefold() == "isbn"
        )
        method = api.get(
            "/orders/acquisition-methods", limit=1
        )["acquisitionMethods"][0]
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
                        "details": {
                            "productIds": [
                                {
                                    "productId": unique("978-3-11"),
                                    "productIdType": isbn_type["id"],
                                }
                            ]
                        },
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
            {
                "invoiceId": invoice["id"],
                "poLineId": line_id,
                "total": 10.0,
                "subTotal": 10.0,
            },
        )
        api.post(f"/invoice/invoices/{invoice['id']}/approve", {})
        api.post(
            f"/invoice/invoices/{invoice['id']}/pay",
            {"amount": 10.0, "currency": "USD"},
        )

        mapping_path = _write_mapping(
            tmp_path,
            material_type=material_type["name"],
            publication_type="book",
        )
        settings = _settings(
            mapping_path=mapping_path,
            source_name=unique("publication"),
        )
        PortalSettings.objects.create(
            home_institution_name=os.environ["IBIS_TEST_INSTITUTION"],
            home_currency="EUR",
        )
        summary = sync_module1(settings, builder=build_module1_xml)

        assert summary.status == "imported"
        assert summary.counts["publications"] == 1
        assert summary.counts["contracts"] == 0
        assert summary.counts["amounts_paid"] == 1

        source = Source.objects.get(name=settings.source_name)
        publication = Publication.objects.get(import_record__source=source)
        assert publication.publication_type == "book"
        primary = publication.identifiers.get(role="primary")
        assert primary.type == "isbn"
        amount = AmountPaid.objects.get(invoice__publication=publication)
        assert amount.amount == Decimal("10.0")
        assert amount.vat is None
        assert amount.cost_type == "other"
        assert Invoice.objects.filter(publication=publication).count() == 1
    finally:
        api.close()


def _write_mapping(
    tmp_path: Path,
    *,
    material_type: str,
    publication_type: str,
    vat_adjustment_ids: tuple[str, ...] = (),
) -> Path:
    path = tmp_path / "mapping.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "publication_type": {
                    "material_type": {material_type: publication_type}
                },
                "vat": {"adjustment_ids": list(vat_adjustment_ids)},
            }
        ),
        encoding="utf-8",
    )
    return path


def _settings(mapping_path: Path, source_name: str) -> SyncSettings:
    return SyncSettings(
        folio_base_url=os.environ["FOLIO_TEST_BASE_URL"],
        folio_tenant=os.environ["FOLIO_TEST_TENANT"],
        folio_username=os.environ["FOLIO_TEST_USERNAME"],
        folio_password=os.environ["FOLIO_TEST_PASSWORD"],
        source_name=source_name,
        mapping_path=mapping_path,
        schema_path=Path("docs/xsd/opencost_ibis.xsd"),
    )
```

**Step 2: Run the test to verify it fails**

```bash
export FOLIO_TEST_BASE_URL=<printed-stack-url>
export FOLIO_TEST_TENANT=<tenant>
export FOLIO_TEST_USERNAME=<user>
export FOLIO_TEST_PASSWORD=<password>
export IBIS_TEST_INSTITUTION="Integration Library"
uv run pytest tests/integration/test_module1_publication.py -m integration -v
```

Expected RED: `build_module1_xml` is missing or the publication path is not yet
implemented. Then GREEN after Plan B lands.

**Step 3: Strengthen the assertions**

- Assert the primary identifier value is the seeded product ID or the instance
  HRID, depending on the seeded order line.
- Assert `Invoice.invoice_number` matches the seeded `folioInvoiceNo`.
- Assert `Invoice.amount_invoice == Decimal("10.0")`.
- Assert no `InvoiceGroup` exists for the publication.

Do not weaken assertions to make the test pass. If FOLIO returns a different
shape, adapt the payload and the mapping, not the expected amount.

**Acceptance:** the test seeds its own data, runs the real
plugin/importer/sync, and proves a publication with net amount, gross invoice,
and no invoice group.

---

## Task C2: Add the end-to-end contract and VAT test

**Files:**
- Create: `tests/integration/test_module1_contract.py`
- Modify: `tests/integration/folio_api.py` only if the pinned FOLIO version
  requires a helper for tags or invoice adjustments.

**Step 1: Seed an ongoing order with contract tags**

The order line carries the tags Plan B expects:

```python
tags = {
    "tagList": [
        f"ibis:contract-id={contract_id}",
        "ibis:contract-id-type=opencostid",
        "ibis:contract-period-start=2026-01-01",
        "ibis:contract-period-end=2026-12-31",
    ]
}
```

Use `contract_id = unique("opencostid")`. Add the tags to the PO line payload
when creating the order. If the pinned FOLIO version rejects unknown tags on
create, create the line, then `PUT` the tag list to the line; add a `put`
helper to `tests/integration/folio_api.py` only if needed.

Seed:

- one ongoing order with one line;
- fiscal year with a known period;
- one paid invoice with one invoice line and no adjustments.

**Step 2: Write the failing test**

Assert:

- `summary.counts["contracts"] == 1`
- `summary.counts["publications"] == 0`
- `Contract.contract_name` equals the seeded title
- `Contract.participation_from == "2026-01-01"`
- `Contract.participation_to == "2026-12-31"`
- primary identifier value equals the tag value and type is `opencostid`
- `InvoiceGroup.group_id` equals the fiscal-year code
- `InvoiceGroup.invoices_period_from/to` equal the fiscal-year period
- `AmountPaid.amount == Decimal("1500.0")`
- `AmountPaid.cost_type == "read"`
- `AmountPaid.vat is None`

**Step 3: Add the VAT case**

Extend the same test module with a second test:

1. Create an invoice adjustment configuration through the pinned FOLIO
   endpoint. Use the adjustment ID returned by FOLIO; do not hardcode one.
2. Create a paid invoice with:
   - `subTotal = 1000.00`;
   - one VAT adjustment of `190.00`;
   - `total = 1190.00`.
3. Write a temporary mapping file whose `vat.adjustment_ids` contains the
   created adjustment ID.
4. Run the sync and assert:
   - `AmountPaid.amount == Decimal("1000.00")`
   - `AmountPaid.vat == Decimal("190.00")`
   - `Invoice.amount_invoice == Decimal("1190.00")`

The exact adjustment payload is pinned by the FOLIO version in Plan A. Adapt
the payload, not the expected net/VAT split. If the adjustment cannot be
created through the API, add the minimum baseline adjustment to Plan A's seed;
do not write gross as net.

**Acceptance:** the contract test proves strict tag handling, participation,
invoice grouping, and `cost_type=read`; the VAT test proves mapped net/VAT
values without double counting.

---

## Task C3: Add the unrepresentable-data test

**Files:**
- Create: `tests/integration/test_module1_skips.py`
- Modify: `tests/integration/folio_api.py` only if an encumbrance helper is
  missing.

**Step 1: Seed an unrepresentable record**

- Create an ongoing order without contract tags.
- Approve it.
- Create an unreleased encumbrance for the line.

**Step 2: Write the failing test**

Assert:

- `summary.status == "imported"`
- `summary.counts["contracts"] == 0`
- no `Contract` row exists for the source
- `summary.warnings` contains the missing contract tag warning
- `summary.warnings` contains an unreleased-encumbrance warning if the line
  also has an encumbrance
- no `Reservation` model exists (it is removed)

This proves Plan B skips unrepresentable data instead of inventing contract IDs
or writing reservations.

**Step 3: Run and verify**

```bash
uv run pytest tests/integration/test_module1_skips.py -m integration -v
```

Expected RED until Plan B warning paths are implemented; then GREEN.

**Acceptance:** unrepresentable records produce warnings and no invalid XML
rows.

---

## Task C4: Add the integration CI job (deferred/blocked)

**Status:** Deferred. The IBIS repository is public; attaching a self-hosted
runner to a public repository requires a deliberate trust model and is not
appropriate as an unreviewed default. No dedicated high-memory runner or
larger GitHub-hosted runner budget is available yet. C1–C3 and C5 can be
implemented and run locally against `FOLIO_TEST_BASE_URL`; C4 is the only task
blocked on runner infrastructure. Do not commit an enabled self-hosted CI job
until the runner type and trust model are decided.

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

**Acceptance:** deferred until a suitable runner is available. When enabled, a
clean integration run starts the stack, seeds baseline data, runs the
publication/contract/VAT/skip tests, and removes the stack even when a test
fails. The workflow must not be enabled on a public repository with an
untrusted self-hosted runner.

---

## Task C5: Finish unit CI and operator documentation

**Files:**
- Modify: `README.md`
- Create: `docs/module-1-folio.md`
- Modify: `docs/production.md`
- Modify: `zensical.toml`

**Step 1: Document the application**

Add a user/operator guide for Module 1 covering the actual portal workflow:

- **Portal Settings** (`/settings/`):
  - home institution (name, name type, optional identifier value/type),
    used as the paying institution in openCost XML;
  - home currency (display/default currency for Module 1);
  - the settings are a singleton; changes affect subsequent syncs.
- **FOLIO environment variables** (kept in `.envs/...`, never in the UI):
  - `FOLIO_BASE_URL`, `FOLIO_TENANT`, `FOLIO_USERNAME`, `FOLIO_PASSWORD`;
  - optional `IBIS_SOURCE_NAME`, `IBIS_MAPPING_FILE`, `IBIS_SCHEMA_FILE`;
  - note that `IBIS_INSTITUTION_NAME` is no longer used; the institution comes
    from Portal Settings.
- **First source and sync button**:
  - the Dashboard has no sync button until a `Source` exists;
  - the first run must be started with
    `uv run python manage.py sync_module1 --source folio-diku`
    (or another source name);
  - this creates/updates the `Source` and imports the first snapshot;
  - afterwards `/module-1/` shows a sync button for each `Source`;
  - pressing it POSTs to `/module-1/sync/`, runs the same sync, and redirects
    back with success/error/warning messages.
- **Mapping file** (`config/ibis-mapping.yaml` or `IBIS_MAPPING_FILE`):
  - `publication_type` levels (`statistical_code`,
    `mode_of_issuance`, `instance_type`, `material_type`) and their priority;
  - an explicit `ibis:publication-type=<value>` tag overrides configuration;
  - targets are COAR publication types (e.g. `book`, `journal`);
  - `vat.adjustment_ids` lists FOLIO adjustment IDs that represent VAT;
  - unknown adjustments make the affected invoice skipped with a warning.
- **Missing publication type / skipped contracts**:
  - explain the warning messages and when to add a mapping or contract tags.
- the publication/contract split and strict contract tags
  (`ibis:contract-id`, `ibis:contract-id-type`, `ibis:contract-period-end`,
  optional start);
- net/VAT semantics and the gross `amount_invoice`;
- that reservations/encumbrances are not exported;
- link to `docs/testing/folio-stack.md` for the disposable FOLIO test stack
  instead of duplicating the test-stack lifecycle here.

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

---

## Task C6: Final acceptance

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
- Publications and contracts are imported with exact net amounts and VAT.
- Contract tags are required; missing tags produce warnings and no contract.
- Unreleased encumbrances produce warnings and no rows.
- No `Resource`, `CostItem`, `CostPeriod`, or `Reservation` rows exist.
- Stack teardown removes containers and test data.
- No developer or production FOLIO instance is contacted.
- CI reflects the same two tiers.

## Handoff back to Plan B/Plan A

If a test exposes a mapping or importer bug, fix it in Plan B with a unit test;
do not patch the integration test around it. If the stack cannot provide
required reference data (for example VAT adjustments), add the minimum record to
Plan A's baseline seed; do not hardcode FOLIO IDs in Plan C.

Plan A remains schema-agnostic. Plan C owns the Module 1 assertions and must
not push `publication`/`contract` domain logic into Plan A.
