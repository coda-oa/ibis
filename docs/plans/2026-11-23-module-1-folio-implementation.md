# Module 1: FOLIO → IBIS Implementation Plan

> **Execution note:** Work through the tasks in order with TDD. The user commits;
> ignore the per-task commit blocks below.
>
> **Revised 2026-12-10:** Target contract is ADR 0005
> (`docs/adr/0005-opencost-publication-contract.md`): openCost
> `publication`/`contract`, profile `docs/xsd/opencost_ibis.xsd`. The old
> `resource` plan is obsolete.

**Status:** Done — Tasks 1–22 implemented and verified; Plan C C6 accepted against the fresh R1-2026 FOLIO stack.

**Goal:** Build the Module 1 pipeline that reads acquisition data from FOLIO,
maps it to openCost `publication` and `contract`, validates the XML against the
IBIS profile, and stores a source-scoped projection in the IBIS portal with a
read-only dashboard.

**Scope:** Plan B only: plugin, portal ingestion, sync, and dashboard. The
disposable FOLIO stack is Plan A
(`docs/plans/2026-11-24-folio-test-stack.md`); end-to-end tests, integration CI,
and final documentation are Plan C
(`docs/plans/2026-11-24-module-1-integration.md`).

**Target contract:**

- `docs/xsd/opencost_ibis.xsd` — valid, vendored profile.
- Root element `data`; children are `publication` and `contract`.
- `publication` requires a primary identifier, institution, `publication_type`,
  and `cost_data`.
- `contract` requires `contract_name`, institution, `participation`,
  `primary_identifier` (`ESAC` or `opencostid`), and `cost_data`.
- Booking fields on `amount_paid` are optional.
- `medium`, `scope`, `resource_type`, `mechanism`, `vendor`,
  `amounts_reserved`, `cost_type=acquisition` are not part of the profile.

---

## Status of the task map

| Task | State |
|---|---|
| Task 1: dependencies and test layout | Done |
| Task 2: vocabularies and XSD parity | Done; targets the profile |
| Task 3: contract dataclasses | Done; `PublicationData`, `ContractData` |
| Task 4: FOLIO login | Done |
| Task 5: relogin and pagination | Done |
| Task 6: publication-type and VAT mapping | **Done**; replaces the old resource mapping |
| Task 7: endpoint catalog and fixtures | **Done**; capture tooling removed, fixtures curated |
| Task 8: XML writer | **Done**; publication/contract with XSD validation |
| Task 9: snapshot collection | **Done** |
| Task 10: map paid lines to publications/contracts | **Done**; merged old Tasks 10–13 |
| Task 14: unsupported records and warnings | **Done**; warnings tested |
| Task 15: plugin pipeline | **Done** |
| Task 15a: `export` CLI | **Done** |
| Tasks 16–22: portal, sync, dashboard | **Done** |
| Task 21a: Portal Settings page | **Done** |

Tasks 1–5 are already implemented and green. Do not repeat them. Task 6 is
rewritten below because its old `resource_type`/`scope` mapping no longer has a
target in the XML contract.

---

## Preconditions

- Step 0 is executed: old `config/data/`, old `config/actions/`, old tests and
  the `data` migrations are removed.
- `docs/xsd/opencost_ibis.xsd` and `docs/xsd/opencost_types_ibis.xsd` compile
  and represent the accepted profile.
- The obsolete `docs/examples` discussion documents were removed. Valid
  profile examples live under `tests/fixtures/opencost/`.
- FOLIO is used only for curated fixtures in Plan B; unit tests never touch
  FOLIO.
- Integration tests and the disposable FOLIO stack belong to Plan A/C and
  require `FOLIO_TEST_BASE_URL`.
- **Local FOLIO from inside Docker:** use
  `http://host.docker.internal:8000` (Kong), not `localhost`.
- `config/ibis-mapping.yaml` contains publication-type mappings and VAT
  adjustment IDs. It contains no `resource_type` or `scope`.
- Unit tests use `httpx.MockTransport` for FOLIO; no test mocks our own
  orchestration internals.

---

## Decisions for this revision

These decisions are binding for Plan B:

1. **Portal projection is normalized.** Store `Publication`, `Contract`,
   `Institution`, identifiers, `Invoice`, `InvoiceGroup`, `AmountPaid`, and
   `PartOfContract` in `config/data/`. Do not store only raw XML and totals.
2. **`publication_type` comes from configuration.** Map FOLIO material type,
   instance type, mode of issuance, or statistical code to a COAR value. An
   explicit `ibis:publication-type` tag wins. Unknown type means: warn and skip
   the record; never guess and never emit an invalid COAR value.
3. **Contracts are strict.** Export a contract only when the FOLIO order line
   carries all required tags:
   - `ibis:contract-id=<value>`
   - `ibis:contract-id-type=ESAC|opencostid`
   - `ibis:contract-period-end=YYYY-MM-DD`
   The start date may come from `ibis:contract-period-start`; otherwise use the
   FOLIO fiscal-year start, then the order approval date. Missing ID, type, or
   end date means: warn and skip. Do not invent an ID or an end date.
4. **VAT is configured.** `config/ibis-mapping.yaml` lists the FOLIO
   adjustment IDs that represent VAT. Invoices with unmapped adjustments are
   skipped with a warning. No gross amount is written as net.
5. **Encumbrances are not exported.** `amounts_reserved` does not exist in the
   profile. Unreleased encumbrances produce a warning, never a record.
6. **One invoice element is one invoice occurrence.** A repeated invoice header
   for multiple entities is represented by separate invoice rows so the
   per-entity amount shares remain correct. Dashboard totals sum
   `AmountPaid.amount`, not `Invoice.amount_invoice`.
7. **Invoice-level VAT adjustments are supported only when `prorate=true`.**
   Line-level adjustments are applied to their own invoice line. A
   non-prorated invoice-level VAT adjustment with multiple lines is not
   allocatable and is rejected with a warning.

---

## Architecture target (SOLID)

- **`ibis_opencost/` — shared contract.** `vocab.py` and `model.py` hold the
  openCost vocabularies and immutable contract dataclasses. Neither Django nor
  httpx.
- **`ibis_folio/` — FOLIO adapter.**
  - `client.py` — HTTP/auth/pagination.
  - `endpoints.py` — collection catalog.
  - `snapshot.py` — one read-only FOLIO snapshot.
  - `mapping.py` — publication-type and VAT configuration.
  - `mapper/helpers.py` — indexing, tag helpers, date helpers.
  - `mapper/core.py` — inclusion, entity routing, public `map_records`.
  - `mapper/classification.py` — publication type, cost type, contract tags.
  - `mapper/periods.py` — invoice groups, invoices, amounts, VAT.
  - `mapper/__init__.py` — public re-exports (`map_records`).
  - `writer.py` — publication/contract XML, XSD validation.
  - `pipeline.py` — collect → map → write.
  - `cli.py` / `__main__.py` — standalone export.
- **`config/data/` — Django data app.** Models and migrations only.
  - `models/` — one file per model, re-exported by `models/__init__.py`.
  - `migrations/`.
- **`config/readers/` — read/projection logic.**
  - `module_1.py` — dashboard report DTO.
- **`config/actions/` — effectful operations and integration.**
  - `import_validation.py`, `module1_import.py`, `import_normalizer.py`
  - `folio_settings.py`, `folio_ports.py`, `folio_adapter.py`, `folio_sync.py`
- **`config/interfaces/http/`** — thin views/URLs/templates.
- **Dependency rule:** `config.data.models`, `config.readers`, and
  `config.actions` must not import `config.interfaces`. Only
  `config.actions.folio_adapter` imports `ibis_folio`.
- **Public seams:** `FolioClient`, `collect`, `map_records`, `write_xml`,
  `build_module1_xml`, `import_module1_xml`, `sync_module1`, views, commands.

---

## Conventions

- Run every command from the repository root inside the dev container.
- TDD is mandatory: write the failing test, run it, implement, run it.
- **No git commits.** The user commits.
- Test names use `test__<given>__<when>__<then>`; one behaviour per test.
- Unit tests live under `tests/unit/`; integration tests under
  `tests/integration/` and carry `@pytest.mark.integration`.
- Decimal values are `decimal.Decimal`; dates crossing the plugin boundary are
  ISO strings.
- The plugin must never import Django. The portal may import `ibis_folio` only
  in `config/actions/folio_adapter.py`.
- No test calls `_`-prefixed helpers.

---

# Phase A — Plugin foundation and contract mapping

## Task 1–5: Completed foundation

Already implemented and covered by tests:

- `ibis_folio/client.py`, `ibis_folio/config.py`
- `ibis_opencost/vocab.py`, `ibis_opencost/model.py`
- `tests/unit/plugin/test_client_auth.py`
- `tests/unit/plugin/test_client_pagination.py`
- `tests/unit/plugin/test_config.py`
- `tests/unit/plugin/test_model.py`
- `tests/unit/plugin/test_publication_contract_model.py`
- `tests/unit/plugin/test_vocab.py`

No action. Keep the tests green.

---

## Task 6: Replace resource mapping with publication-type and VAT configuration

**Files:**
- Modify: `ibis_folio/mapping.py`
- Modify: `config/ibis-mapping.yaml`
- Create: `tests/fixtures/opencost/mapping-valid.yml`
- Create: `tests/fixtures/opencost/mapping-invalid-unknown-level.yml`
- Create: `tests/fixtures/opencost/mapping-invalid-non-string-target.yml`
- Modify: `tests/unit/plugin/test_mapping.py`
- Modify: `ibis_opencost/vocab.py` (remove legacy `ResourceType`/`Scope`)

**Step 1: Write the failing tests**

Each valid and invalid mapping is a real YAML file, so every test follows the
production path: read file, parse YAML, normalize keys, resolve targets. One
invalid file per error keeps the failure mode visible in the filename.

`tests/fixtures/opencost/mapping-valid.yml`:

```yaml
publication_type:
  statistical_code: {}
  mode_of_issuance: {}
  instance_type:
    "Text": journal
  material_type:
    "  Buch  ": book
vat:
  adjustment_ids:
    - adjustment-vat-1
```

`tests/fixtures/opencost/mapping-invalid-unknown-level.yml`:

```yaml
publication_type:
  material_type:
    Buch: book
  nope: {}
```

`tests/fixtures/opencost/mapping-invalid-non-string-target.yml`:

```yaml
publication_type:
  material_type:
    Buch: [book]
```

```python
from pathlib import Path

import pytest

from ibis_folio.mapping import MappingConfig

FIXTURES = Path(__file__).parents[2] / "fixtures" / "opencost"
VALID_MAPPING = FIXTURES / "mapping-valid.yml"
UNKNOWN_LEVEL_MAPPING = FIXTURES / "mapping-invalid-unknown-level.yml"
NON_STRING_TARGET_MAPPING = FIXTURES / "mapping-invalid-non-string-target.yml"


def test__mapping__normalizes_keys_and_reads_targets():
    mapping = MappingConfig.load(VALID_MAPPING)

    assert mapping.lookup_publication_type("material_type", "buch") == "book"
    assert mapping.lookup_publication_type("instance_type", "text") == "journal"


def test__mapping__vat_adjustment_is_recognized():
    mapping = MappingConfig.load(VALID_MAPPING)

    assert mapping.is_vat_adjustment("adjustment-vat-1")
    assert not mapping.is_vat_adjustment("adjustment-other")


def test__mapping__unknown_level__raises():
    with pytest.raises(ValueError, match="unknown publication_type level"):
        MappingConfig.load(UNKNOWN_LEVEL_MAPPING)


def test__mapping__non_string_target__raises():
    with pytest.raises(TypeError, match="must be a string"):
        MappingConfig.load(NON_STRING_TARGET_MAPPING)
```

**Step 2: Verify RED**

`uv run pytest tests/unit/plugin/test_mapping.py -v`

Expected: FAIL because `MappingConfig` still exposes `resource_type`/`scope`.

**Step 3: Implement the mapping**

`config/ibis-mapping.yaml`:

```yaml
publication_type:
  statistical_code: {}
  mode_of_issuance: {}
  instance_type: {}
  material_type: {}
vat:
  adjustment_ids: []
```

`ibis_folio/mapping.py`:

- `type PublicationTypeLevel = Literal["statistical_code", "mode_of_issuance", "instance_type", "material_type"]`
- `PUBLICATION_TYPE_LEVELS` is the corresponding frozenset.
- `MappingConfig` has:
  - `publication_type: Mapping[PublicationTypeLevel, Mapping[str, str]]`
  - `vat_adjustment_ids: frozenset[str]`
  - `lookup_publication_type(level, value) -> str | None`
  - `is_vat_adjustment(adjustment_id) -> bool`
- `load(path)`:
  - requires a mapping at the root;
  - normalizes source keys with `strip().casefold()`;
  - rejects unknown levels;
  - requires string targets;
  - reads `vat.adjustment_ids` as a list of strings.
- Empty sections are valid.

Remove `ResourceType` and `Scope` from `ibis_opencost.vocab`. No mapper code
may import them.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/plugin/test_mapping.py tests/unit/plugin/test_vocab.py -v`

---

## Task 7: Curated FOLIO fixtures (completed)

The capture tooling is already removed. Keep:

- `ibis_folio/endpoints.py`
- `tests/fixtures/folio/*.json`
- `tests/fixtures/folio/README.md`
- `tests/fixtures/folio/MANIFEST.json`

Fixtures are extended manually with FOLIO-shaped records. Do not add live
capture back into Plan B.

---

## Task 8: Implement the publication/contract XML writer

**Files:**
- Create: `ibis_folio/writer.py`
- Create: `tests/unit/plugin/test_writer.py`

**Step 1: Write the failing tests**

```python
from decimal import Decimal
from pathlib import Path

import pytest
import xmlschema

from ibis_folio.writer import XmlValidationError, write_xml
from ibis_opencost.model import (
    BibliographicInformation,
    ContractAmountPaid,
    ContractCostData,
    ContractData,
    ContractInvoiceData,
    ContractInvoiceGroup,
    Identifier,
    Institution,
    PublicationAmountPaid,
    PublicationCostData,
    PublicationData,
    PublicationInvoiceData,
    PublicationPrimaryIdentifier,
)
from ibis_opencost.vocab import (
    ContractCostType,
    ContractPaymentModel,
    ContractPrimaryIdType,
    InstitutionIdType,
    InstitutionNameType,
    PaymentStatus,
    PublicationCostType,
    PublicationPrimaryIdType,
)

ROOT = Path(__file__).parents[3]
XSD = ROOT / "docs" / "xsd" / "opencost_ibis.xsd"
INSTITUTION = Institution(
    name="Example Library",
    name_type=InstitutionNameType.FULL,
    id_value="https://ror.org/example",
    id_type=InstitutionIdType.ROR,
)


def publication() -> PublicationData:
    return PublicationData(
        institution=INSTITUTION,
        publication_type="book",
        primary_identifier=PublicationPrimaryIdentifier(
            id=Identifier(
                value="9783110000000", type=PublicationPrimaryIdType.ISBN
            )
        ),
        secondary_identifiers=(
            Identifier(value="in00000000009", type="local"),
        ),
        cost_data=PublicationCostData(
            invoices=(
                PublicationInvoiceData(
                    currency="EUR",
                    number="DG-1",
                    creditor="De Gruyter",
                    invoice_date="2026-11-10",
                    paid_date="2026-11-10",
                    amount_invoice=Decimal("120.00"),
                    amounts_paid=(
                        PublicationAmountPaid(
                            currency="EUR",
                            amount=Decimal("112.15"),
                            cost_type=PublicationCostType.OTHER,
                            vat=Decimal("7.85"),
                            payment_status=PaymentStatus.PAYMENT_COMPLETED,
                            cost_centre="KST-1",
                        ),
                    ),
                ),
            )
        ),
    )


def contract() -> ContractData:
    return ContractData(
        contract_name="Journal subscription",
        institution=INSTITUTION,
        participation_from="2026-01-01",
        participation_to="2026-12-31",
        primary_identifier=Identifier(
            value="ESAC-EXAMPLE", type=ContractPrimaryIdType.ESAC
        ),
        cost_data=ContractCostData(
            invoice_groups=(
                ContractInvoiceGroup(
                    group_id="FY2026",
                    invoices_period_from="2026-01-01",
                    invoices_period_to="2026-12-31",
                    invoices=(
                        ContractInvoiceData(
                            currency="EUR",
                            number="54321",
                            creditor="Creditor 1",
                            invoice_date="2026-10-13",
                            amount_invoice=Decimal("1000.00"),
                            amounts_paid=(
                                ContractAmountPaid(
                                    currency="EUR",
                                    amount=Decimal("1000.00"),
                                    cost_type=ContractCostType.READ,
                                    payment_model=ContractPaymentModel.FLAT_RATE,
                                ),
                            ),
                        ),
                    ),
                ),
            )
        ),
    )


def test__write_xml__publication__validates_against_profile():
    raw = write_xml([publication()], XSD)

    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())


def test__write_xml__contract__validates_against_profile():
    raw = write_xml([contract()], XSD)

    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())


def test__write_xml__bibliographic_information__validates_against_profile():
    item = publication()
    item = PublicationData(
        institution=item.institution,
        publication_type=item.publication_type,
        primary_identifier=PublicationPrimaryIdentifier(
            bibliographic_information=BibliographicInformation(
                title="Example book", publisher="Example Press", is_part_of="Series A"
            )
        ),
        cost_data=item.cost_data,
    )

    raw = write_xml([item], XSD)

    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())


def test__write_xml__invalid_currency__raises():
    item = publication()
    invoice = item.cost_data.invoices[0]
    invalid_invoice = PublicationInvoiceData(
        currency="eur",
        number=invoice.number,
        invoice_date=invoice.invoice_date,
        amounts_paid=invoice.amounts_paid,
    )
    invalid = PublicationData(
        institution=item.institution,
        publication_type=item.publication_type,
        primary_identifier=item.primary_identifier,
        cost_data=PublicationCostData(invoices=(invalid_invoice,)),
    )

    with pytest.raises(XmlValidationError, match="currency"):
        write_xml([invalid], XSD)
```

**Step 2: Verify RED**

`uv run pytest tests/unit/plugin/test_writer.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement the writer**

Public API:

```python
def write_xml(
    records: Sequence[PublicationData | ContractData],
    schema_path: Path,
) -> bytes:
```

Rules:

- Root `<data xmlns="https://opencost.de">`.
- Publication element order may use `xs:all`; emit:
  - `publication_type`
  - `primary_identifier` with exactly one of `doi`, `id`, or
    `bibliographic_information`
  - optional `secondary_identifiers` with repeated `<id>`
  - optional `host_item` with repeated `<id>`
  - `institution`
  - optional `external_costsplitting`
  - `cost_data` with invoices and optional `part_of_contract`
- Contract element order:
  - `contract_name`
  - `institution`
  - `participation` with `from` and `to`
  - `primary_identifier` with `value` and `type` directly
  - optional `secondary_identifiers` with repeated `<id>`
  - `cost_data` with one or more `invoice_group`
- Invoice groups: emit `group_id`, `invoices_period`, then invoices. This is
  valid against the profile’s choice plus trailing invoice sequence.
- Invoice:
  - optional `amount_invoice` (`currency`, `amount`);
  - optional `invoice_number`, `creditor`;
  - `dates` with `invoice` and/or `paid`;
  - `amounts_paid` with at least one `amount_paid`.
- Amount paid:
  - `currency`, `amount`, `cost_type`, optional `vat`;
  - optional internal fields in profile order.
- Institution: `name` (`value`, `type`), optional `id` (`value`, `type`).
- Identify raw XML errors with `xmlschema.iter_errors`; raise
  `XmlValidationError` with up to five reasons.
- Decimal formatting uses `format(value, "f")`.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/plugin/test_writer.py -v`

---

## Task 9: Collect one read-only FOLIO snapshot

**Files:**
- Create: `ibis_folio/snapshot.py`
- Create: `tests/unit/plugin/test_snapshot.py`

**Step 1: Write the failing test**

```python
from ibis_folio.snapshot import FolioSnapshot, collect


class FakeClient:
    def get_all(self, path, collection_key, query=None):
        if path == "/orders/order-lines":
            return ([{"id": "line-1"}], ["one warning"])
        return ([], [])


def test__collect__fills_snapshot_and_keeps_warnings():
    snapshot = collect(FakeClient())

    assert isinstance(snapshot, FolioSnapshot)
    assert snapshot.order_lines == ({"id": "line-1"},)
    assert snapshot.invoices == ()
    assert snapshot.warnings == ("one warning",)
```

**Step 2: Verify RED**

Expected: `ModuleNotFoundError`.

**Step 3: Implement**

- `FolioSnapshot` has one tuple field per `COLLECTIONS` entry, including
  `identifier_types`, plus `warnings`.
- `collect(client)` loops over `COLLECTIONS`, calls
  `client.get_all(path, key, query=query)`, stores tuples, and accumulates
  warnings.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/plugin/test_snapshot.py -v`

---

## Task 10: Map paid FOLIO lines to publications and contracts

> **Revised 2026-12-15:** Old Tasks 10–13 are merged into one mapper slice.
> `PublicationData` and `ContractData` require inclusion, identity, routing,
> classification, contract tags, and cost data together; intermediate invalid
> objects would be discarded immediately.

**Files:**
- Create: `ibis_folio/mapper/__init__.py`
- Create: `ibis_folio/mapper/helpers.py`
- Create: `ibis_folio/mapper/index.py`
- Create: `ibis_folio/mapper/classification.py`
- Create: `ibis_folio/mapper/periods.py`
- Create: `ibis_folio/mapper/core.py`
- Create: `tests/unit/plugin/test_mapper_identity.py`
- Create: `tests/unit/plugin/test_mapper_classification.py`
- Create: `tests/unit/plugin/test_mapper_contracts.py`
- Create: `tests/unit/plugin/test_mapper_invoices.py`

**Step 1: Write the failing tests**

All tests call the public seam:

```python
records, warnings = map_records(snapshot, mapping, INSTITUTION)
```

Test groups:

- Inclusion:
  - paid invoice line → record
  - approved line without paid invoice → skipped
  - unapproved line with only unreleased encumbrance → warning, skipped
  - encumbrances never become records
- Identity:
  - product ID UUID resolves through `identifier_types`
  - DOI preferred over ISBN
  - ISBN used as primary when no DOI
  - bibliographic information used when no primary ID
  - title falls back to instance title, then `Untitled (<poLineNumber>)`
  - secondary identifiers deduplicated
- Routing and classification:
  - one-time line → publication
  - ongoing line → contract
  - package line → contract
  - publication type from explicit tag, then statistical code, mode of
    issuance, instance type, material type
  - missing publication type → warning, skipped
  - conflicting explicit publication-type tags → warning, skipped
  - publication cost type defaults to `other`
  - contract cost type defaults to `read`
  - valid cost-type tags override the defaults
- Contracts:
  - required tags produce a contract with participation and primary ID
  - missing ID/type/end date → warning, skipped
  - invalid ID type → warning, skipped
  - start falls back to fiscal-year start, then order approval date
  - contract name uses title fallback
- Invoices and VAT:
  - publication invoice uses line `subTotal` as net
  - configured VAT adjustment is emitted separately
  - unmapped adjustment → invoice/record warning, skipped
  - contract invoices grouped by fiscal year
  - invoice group uses fiscal-year period
  - missing fiscal year falls back to invoice number/date
  - `amount_invoice` uses gross total
  - paid invoice sets `payment_status=payment completed` and processing date

**Step 2: Verify RED**

`uv run pytest tests/unit/plugin/test_mapper_*.py -v`

Expected: `ModuleNotFoundError: ibis_folio.mapper`.

**Step 3: Implement**

Public API:

```python
def map_records(
    snapshot: FolioSnapshot,
    mapping: MappingConfig,
    institution: Institution,
) -> tuple[list[PublicationData | ContractData], list[str]]:
```

**Inclusion**

- Index invoice lines by `poLineId`.
- Only invoice lines whose invoice `status == "Paid"` are cost-bearing.
- A line is exported only with at least one paid invoice line.
- Approved lines without a paid invoice are skipped silently.
- Unreleased encumbrances warn and are never mapped.

**Identity**

- Resolve `productIdType` UUIDs through `snapshot.identifier_types`.
- Map resolved names to supported publication ID types.
- Primary preference: DOI, ISBN, other primary-compatible type,
  then `BibliographicInformation`.
- Bibliographic fallback uses the title and vendor organization name.
- Secondary identifiers: remaining supported product IDs, instance
  identifiers, and instance HRID as `local`; deduplicate `(value, type)`.
- Unsupported identifier types are not emitted as profile identifiers.

**Routing and classification**

- Contract if `order.orderType == "Ongoing"` or `line.isPackage` is true;
  otherwise publication.
- Explicit `ibis:publication-type` tag wins. Then resolve
  `statistical_code`, `mode_of_issuance`, `instance_type`, `material_type`
  through the snapshot and `MappingConfig`.
- More than one explicit publication-type value: warning and skip.
- No publication type: warning and skip.
- Publication cost type defaults to `PublicationCostType.OTHER`.
- Contract cost type defaults to `ContractCostType.READ`.
- Valid tags override the defaults; invalid tags warn and use the default.

**Contracts**

- Look up tags on the PO line, then the purchase order:
  `ibis:contract-id`, `ibis:contract-id-type`,
  `ibis:contract-period-start`, `ibis:contract-period-end`.
- ID, ID type, and end date are required.
- ID type must be `ESAC` or `opencostid`.
- Start: tag, fiscal-year start, order approval date; otherwise warn/skip.
- End before start: warn/skip.
- Contract name uses the shared title fallback.
- Do not invent local contract primary IDs.

**Invoices and VAT**

- Build publication invoices from paid invoice lines.
- Use `subTotal` as net when present; otherwise `total - vat`.
- Mapped VAT adjustment IDs come from `MappingConfig.is_vat_adjustment`.
- Line adjustments apply to their line. Invoice-level VAT with
  `prorate=true` is allocated by `subTotal` share.
- Non-prorated invoice-level VAT with multiple lines, or any unmapped
  adjustment, warns and skips the invoice/record.
- `amount_invoice` uses invoice `total` when present, otherwise net + VAT.
- Normalize ISO timestamps to date strings for processing dates.
- Contract invoices group by fiscal-year ID; group ID is fiscal-year code,
  then invoice number. Group period is fiscal-year period, then invoice date.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/plugin/test_mapper_*.py tests/unit/plugin -v`

## Task 14: Report unsupported records

**Files:**
- Modify: `ibis_folio/mapper/core.py`
- Create: `tests/unit/plugin/test_mapper_warnings.py`

**Step 1: Write the failing tests**

- `test__map__unreleased_encumbrance__warns_as_unrepresentable`
- `test__map__released_encumbrance__is_ignored`
- `test__map__missing_encumbrance_status__warns`
- `test__map__open_ended_contract__warns_and_skips`
- `test__map__publication_without_primary_id__warns_and_skips`
- `test__map__invoice_with_unknown_adjustment__does_not_lose_warning`

**Step 2: Verify RED**

Expected: warnings are missing or records are emitted incorrectly.

**Step 3: Implement**

- Encumbrances are never mapped. For every unreleased encumbrance associated
  with a line, add:
  `"line <id>: unreleased encumbrance is not representable; skipped"`.
  Emit this warning during the initial encumbrance scan, before inclusion
  filtering, so an unapproved line with only a reservation still reports it.
- Missing encumbrance status: warning and ignore.
- Released encumbrances: ignore silently.
- Contract with missing/invalid tags: warning naming the line and missing tag.
- Publication with no primary identifier and no usable bibliographic
  information: warning and skip.
- VAT/adjustment failure: warning from Task 13.
- Deduplicate warnings by exact message.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/plugin/test_mapper_warnings.py -v`

---

## Task 15: Add the plugin pipeline

**Files:**
- Create: `ibis_folio/pipeline.py`
- Create: `tests/unit/plugin/test_pipeline.py`

**Step 1: Write the failing test**

The test uses a mapped snapshot from `folio_builders`, a temporary mapping
file, a fake client, and the real XSD. It asserts that snapshot warnings are
returned and that the generated XML validates.

**Step 2: Verify RED**

Expected: `ModuleNotFoundError`.

**Step 3: Implement**

```python
def build_module1_xml(
    config: FolioConfig,
    *,
    client: FolioReader | None = None,
    schema_path: Path = Path("docs/xsd/opencost_ibis.xsd"),
    mapping_path: Path = Path("config/ibis-mapping.yaml"),
    institution: Institution,
) -> tuple[bytes, list[str]]:
```

- Create/close `FolioClient` only when `client` is not supplied.
- `collect`, `map_records`, `write_xml`.
- Combine snapshot and mapper warnings without duplicates.
- Institution is passed from the portal adapter or CLI; do not embed portal
  settings in the plugin.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/plugin/test_pipeline.py -v`

---

## Task 15a: Add the standalone `export` CLI

**Files:**
- Create: `ibis_folio/cli.py`
- Create: `ibis_folio/__main__.py`
- Create: `tests/unit/plugin/test_cli.py`

**Test:** `test__cli__writes_xml_and_prints_warnings`.

- Environment: `FOLIO_BASE_URL`, `FOLIO_TENANT`, `FOLIO_USERNAME`,
  `FOLIO_PASSWORD`, `IBIS_INSTITUTION_NAME`, `IBIS_MAPPING_FILE`.
- Monkeypatch `cli.build_module1_xml` to return `(b"<data/>", ["warning"])`.
- Assert the output file and printed warning.

**Implementation:**

- `argparse` with `--out` (required).
- Build `FolioConfig` and `Institution`; pass `IBIS_MAPPING_FILE` as a path
  to the pipeline, which loads the mapping.
- Call `build_module1_xml`.
- Write bytes, print warnings.
- `ibis_folio/__main__.py` calls `main()`.

---

# Phase B — Portal ingestion

## Task 16: Create the `config.data` app and normalized models

**Files:**
- Create: `config/data/__init__.py`
- Create: `config/data/apps.py`
- Create: `config/data/models/__init__.py`
- Create: `config/data/models/constants.py`
- Create: `config/data/models/source.py`
- Create: `config/data/models/import_record.py`
- Create: `config/data/models/portal_settings.py`
- Create: `config/data/models/institution.py`
- Create: `config/data/models/publication.py`
- Create: `config/data/models/publication_identifier.py`
- Create: `config/data/models/contract.py`
- Create: `config/data/models/contract_identifier.py`
- Create: `config/data/models/invoice_group.py`
- Create: `config/data/models/invoice.py`
- Create: `config/data/models/amount_paid.py`
- Create: `config/data/models/part_of_contract.py`
- Create: `config/data/migrations/__init__.py`
- Modify: `config/settings.py`
- Create: `tests/unit/portal/test_models.py`

**Step 1: Write the failing tests**

```python
import pytest
from django.db import IntegrityError

from config.data.models import (
    Import,
    Institution,
    PortalSettings,
    Publication,
    Source,
)

pytestmark = pytest.mark.django_db


def test__portal_settings__singleton__rejects_second_row():
    PortalSettings.objects.create(
        home_institution_name="TU Braunschweig",
        home_currency="EUR",
    )

    with pytest.raises(IntegrityError):
        PortalSettings.objects.create(
            home_institution_name="Other Library",
            home_currency="EUR",
        )


def test__portal_settings__currency_must_be_uppercase():
    with pytest.raises(IntegrityError):
        PortalSettings.objects.create(
            home_institution_name="TU Braunschweig",
            home_currency="eur",
        )


def test__source__active_import_is_unique():
    source = Source.objects.create(name="folio-diku")
    Import.objects.create(source=source, raw_xml="<data/>", content_hash="a")

    with pytest.raises(IntegrityError):
        Import.objects.create(source=source, raw_xml="<data/>", content_hash="b")


def test__invoice__publication_owner__has_no_invoice_group():
    source = Source.objects.create(name="folio-diku")
    record = Import.objects.create(source=source, raw_xml="<data/>", content_hash="a")
    institution = Institution.objects.create(
        import_record=record, name="TU Braunschweig"
    )
    publication = Publication.objects.create(
        import_record=record,
        institution=institution,
        publication_type="book",
    )

    invoice = record.invoices.create(publication=publication, currency="EUR")

    assert invoice.contract is None
    assert invoice.invoice_group is None
```

**Step 2: Verify RED**

Expected: `ModuleNotFoundError: config.data`.

**Step 3: Implement**

`Source`:

- `name` (unique);
- `tenant` (optional);
- no institution fields; the home institution is global.

`Import` keeps the source-scoped replacement semantics and one-active-import
constraint.

`PortalSettings` (singleton):

- `home_institution_name`;
- `home_institution_name_type`;
- `home_institution_id_value`, `home_institution_id_type` (optional);
- `home_currency` (uppercase ISO code, default `EUR`);
- check constraint `pk=1` and currency regex.

**Deferred to Module 2 (tracked in an issue):** an IBIS `Organization` tree
(University -> Faculty -> Institute), a `PortalSettings` FK to the home
`Organization`, and linking the import-scoped `Institution` projection to it
for `funded_unit` reporting. For Module 1, `PortalSettings` keeps the home
institution as plain configuration. Do **not** reference the import-scoped
`Institution` model from `PortalSettings`; it is deleted and recreated on each
source replacement.

`Institution`:

- `import_record` FK;
- `name`, `name_type` (choices from `InstitutionNameType`);
- `id_value`, `id_type` (optional, choices from `InstitutionIdType`).

`Publication`:

- `import_record` FK;
- `institution` FK;
- `publication_type` CharField(max_length=255);
- `external_costsplitting` BooleanField(null=True).

`PublicationIdentifier`:

- `publication` FK with `related_name="identifiers"`;
- `role` choices `primary`, `secondary`, `host_item`;
- `value`, `type`;
- unique `(publication, role, value, type)`.

`Contract`:

- `import_record` FK;
- `institution` FK;
- `contract_name`;
- `participation_from`, `participation_to` (ISO date strings).

`ContractIdentifier`:

- `contract` FK with `related_name="identifiers"`;
- `role` choices `primary`, `secondary`;
- `value`, `type`;
- unique `(contract, role, value, type)`.

`InvoiceGroup`:

- `contract` FK with `related_name="invoice_groups"`;
- `group_id`;
- `invoices_period_from`, `invoices_period_to`.

`Invoice`:

- `import_record` FK with `related_name="invoices"`;
- `publication` FK null with `related_name="invoices"`;
- `contract` FK null with `related_name="invoices"`;
- `invoice_group` FK null with `related_name="invoices"`;
- `invoice_number`, `creditor`, `currency`;
- `invoice_date`, `paid_date`;
- `amount_invoice` Decimal null.
- Check constraint: exactly one owner shape:
  - publication owner: `publication` set, `contract`/`invoice_group` null;
  - contract owner: `contract` and `invoice_group` set, `publication` null.
- Unique `(import_record, creditor, invoice_number)` only when
  `invoice_number` is non-empty is **not** required; separate occurrences are
  allowed.

`AmountPaid`:

- `invoice` FK with `related_name="amounts_paid"`;
- `currency`, `amount`, `vat` null;
- `cost_type`, `payment_status`, `payment_method`, `payment_model`;
- internal booking fields (`original_currency`, `original_amount`,
  `gl_account`, `paying_unit`, `cost_centre`, `transfer_reference`, `comment`,
  `processing_date`);
- currency check `^[A-Z]{3}$`.

`PartOfContract`:

- one-to-one `publication`;
- `contract_primary_value`, `contract_primary_type`;
- `group_id` blank.

Add `config.data` to `INSTALLED_APPS`, generate migrations, apply them.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/portal/test_models.py -v`

---

## Task 17: Import validated XML with source-scoped replacement

**Files:**
- Create: `config/actions/__init__.py`
- Create: `config/actions/import_validation.py`
- Create: `config/actions/module1_import.py`
- Create: `tests/unit/portal/test_importer_snapshot.py`

**Step 1: Write the failing tests**

Use a valid profile document built in a fixture, not a stale `resource` example.

- `test__import__invalid_xml__stores_nothing`
- `test__import__invalid_xml_after_valid__keeps_previous_active`
- `test__import__institution_mismatch__stores_nothing`
- `test__import__same_hash__returns_unchanged`
- `test__import__replaces_only_same_source`

**Step 2: Verify RED**

Expected: `ModuleNotFoundError`.

**Step 3: Implement**

`import_validation.py`:

- `schema_path()` returns `docs/xsd/opencost_ibis.xsd`;
- `validate(raw_xml)` returns XSD errors;
- `institution_names(root)` collects
  `publication/institution/name/value` and `contract/institution/name/value`.

`module1_import.py`:

- `ImportStatus`: `IMPORTED`, `UNCHANGED`, `INVALID`.
- `ImportResult`: status, import_id, errors, counts.
- Validate first; on errors return INVALID and store nothing.
- Compare institution names case-insensitively with the single
  `PortalSettings` home institution.
- Hash raw XML; if an active import with the same hash exists, return
  UNCHANGED.
- In a transaction:
  - delete the previous active import’s projections explicitly:
    `previous.publications.all().delete()`,
    `previous.contracts.all().delete()`, and
    `previous.institutions.all().delete()`; child rows use `on_delete=CASCADE`;
  - mark previous REPLACED;
  - create the new active `Import`;
  - call `normalize(record, root)`.

Tasks 17 and 18 form one red-green slice because valid import needs
`normalize`. Run only the invalid-XML test until Task 18 lands.

**Step 4: Verify GREEN after Task 18**

`uv run pytest tests/unit/portal/test_importer_snapshot.py -v`

---

## Task 18: Normalize XML into the normalized domain model

**Files:**
- Create: `config/actions/import_normalizer.py`
- Create: `tests/unit/portal/test_importer_normalization.py`
- Create: `tests/unit/portal/conftest.py`

**Step 1: Write the failing tests**

- `test__normalize__publication__creates_identifiers_and_amounts`
- `test__normalize__contract__creates_groups_and_amounts`
- `test__normalize__part_of_contract__is_linked`
- `test__normalize__counts__match_document`
- `test__normalize__internal_booking_fields__are_stored`

**Step 2: Verify RED**

Expected: `ModuleNotFoundError: config.actions.import_normalizer`.

**Step 3: Implement**

`normalize(record, root)`:

- Iterate `publication` and `contract` elements.
- For each:
  - create `Institution`;
  - create `Publication` or `Contract`;
  - create identifiers with roles:
    - publication primary `doi`/`id`/`bibliographic_information`;
    - publication secondary and host item;
    - contract primary and secondary;
  - create `PartOfContract` for publication cost data;
  - create invoices and amount rows:
    - publication invoices directly under the publication;
    - contract invoice groups and their invoices;
  - create `AmountPaid` rows with all optional booking fields.
- Counts:
  - `publications`, `contracts`, `institutions`, `invoices`, `invoice_groups`,
    `amounts_paid`.
- Empty optional elements become blank/null, never `"None"`.
- Dates remain ISO strings.
- Decimal parsing uses `Decimal(text)`.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/portal/test_importer_snapshot.py tests/unit/portal/test_importer_normalization.py -v`

---

## Task 19: Add sync configuration, ports, adapter, and single-flight lock

**Files:**
- Create: `config/actions/folio_settings.py`
- Create: `config/actions/folio_ports.py`
- Create: `config/actions/folio_adapter.py`
- Create: `config/actions/folio_sync.py`
- Create: `tests/unit/portal/test_folio_sync.py`

**Step 1: Write the failing tests**

- `test__sync__missing_source__is_created`
- `test__sync__valid_xml__is_imported`
- `test__sync__invalid_xml__reports_invalid`
- `test__source_lock__second_run_aborts`
- `test__source_lock__release_on_exception`

Use injected `builder`, `importer`, and `lock_factory`; do not monkeypatch
plugin internals.

**Step 2: Verify RED**

Expected: `ModuleNotFoundError`.

**Step 3: Implement**

`SyncSettings`:

- FOLIO base URL, tenant, username, password;
- source name;
- `mapping_path` (publication-type/VAT config);
- `schema_path` (profile);
- no institution fields; the adapter reads the `PortalSettings` singleton.

`SyncSettings.from_env` reads the same variables as before.

`folio_ports.py`:

- `XmlBuilder` protocol;
- `XmlImporter` protocol;
- `LockFactory` protocol.

`folio_adapter.py`:

- the only portal module that imports `ibis_folio`;
- loads the single `PortalSettings` row;
- builds `FolioConfig` and the home `Institution`;
- calls `build_module1_xml` with the settings mapping path.

`folio_sync.py`:

- `SyncInProgress`;
- `SyncSummary` with status, counts, warnings;
- `source_lock` using PostgreSQL advisory locks;
- `sync_module1(settings, *, builder, importer=import_module1_xml,
  lock_factory=source_lock, source=None)`;
- creates/updates `Source`, runs builder and importer under lock;
- returns counts and builder warnings.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/portal/test_folio_sync.py -v`

---

## Task 20: Add the `sync_module1` management command

**Files:**
- Create: `config/interfaces/management_commands/__init__.py`
- Create: `config/interfaces/management_commands/apps.py`
- Create: `config/interfaces/management_commands/management/__init__.py`
- Create: `config/interfaces/management_commands/management/commands/__init__.py`
- Create: `config/interfaces/management_commands/management/commands/sync_module1.py`
- Modify: `config/settings.py`
- Create: `tests/unit/portal/test_command.py`

**Test:** `test__command__prints_counts`.

- Monkeypatch `SyncSettings.from_env` and `build_module1_xml`.
- Call `call_command("sync_module1", "--source", "folio-diku")`.
- Assert source name, `publications=...`, `contracts=...`, warnings.

**Implementation:**

- `--source`, `--mapping` options.
- Delegate to `sync_module1`.
- Print counts sorted and warnings.

---

# Phase C — Dashboard

## Task 21: Render the Module 1 dashboard

**Files:**
- Create: `config/readers/__init__.py`
- Create: `config/readers/module_1.py`
- Modify: `config/interfaces/http/views.py`
- Modify: `config/interfaces/http/urls.py`
- Create: `config/interfaces/http/templates/module_1.html`
- Create: `tests/unit/portal/test_module_1_view.py`

**Step 1: Write the failing test**

- Active imports only.
- One publication with `book`, one contract with `read`, one replaced import
  with `999.00`.
- Assert paid totals, VAT, publication type, contract cost type, and counts.
- Assert replaced amounts do not appear.

**Step 2: Verify RED**

Expected: `/module-1/` still renders the placeholder.

**Step 3: Implement**

`module_1_report()`:

- active imports only;
- paid rows grouped by currency:
  - `paid = Sum(AmountPaid.amount)`
  - `vat = Sum(AmountPaid.vat)`
- entity counts:
  - publications, contracts;
- breakdown:
  - publication type → paid amount;
  - contract cost type → paid amount;
- active sources with last run;
- no reservations, no `resource_type`, no `medium`, no `scope`.

View/URL/template:

- `/module-1/` renders the report.
- Cards show paid and VAT per currency.
- Breakdown tables show entity and cost type.
- Active sources and last sync are visible.

**Step 4: Verify GREEN**

`uv run pytest tests/unit/portal/test_module_1_view.py -v`

---

## Task 21a: Add the Portal Settings page

**Files:**
- Create: `config/actions/portal_settings.py`
- Create: `config/interfaces/http/forms.py`
- Modify: `config/interfaces/http/views.py`
- Modify: `config/interfaces/http/urls.py`
- Modify: `config/interfaces/http/templates/base.html`
- Create: `config/interfaces/http/templates/portal_settings.html`
- Create: `tests/unit/portal/test_portal_settings_view.py`

**Scope:** v1 has plain text fields, no auth, no Organization tree, and no
currency enum. The page edits the singleton `PortalSettings` row.

**Step 1: Write the failing tests**

- `test__portal_settings__empty__renders_form` — GET `/settings/` renders the
  form with no saved values.
- `test__portal_settings__post__saves_singleton` — POST valid values (with
  `home_currency="eur"`) creates the `PortalSettings` row with normalized
  `"EUR"` and redirects to `/settings/`.
- `test__portal_settings__post__updates_existing` — a second POST updates the
  same singleton; still exactly one row.
- `test__portal_settings__post__invalid_currency__rejects` — `"EURO"` is
  rejected with a form error and nothing is saved.
- `test__portal_settings__post__id_pair__requires_both` — id value and id type
  are either both present or both empty, matching `Institution`.
- `test__portal_settings__navigation__links_page` — the navigation contains a
  `Settings` link and the page marks `settings` as active.

**Step 2: Verify RED**

Expected: `/settings/` is not routed; no form or template exists.

**Step 3: Implement**

`config/actions/portal_settings.py`:

- `get_portal_settings() -> PortalSettings | None` — reads the singleton.
- `save_portal_settings(...) -> PortalSettings` — `update_or_create(pk=1, ...)`.

`config/interfaces/http/forms.py`:

- `PortalSettingsForm` bound to `PortalSettings`; plain text inputs for
  - `home_institution_name`
  - `home_institution_name_type`
  - `home_institution_id_value`
  - `home_institution_id_type`
  - `home_currency`
- `clean_home_currency` strips whitespace, uppercases, and requires `^[A-Z]{3}$`.
- validates that institution id value and id type are set together or both
  blank.

`config/interfaces/http/views.py`:

- `portal_settings(request)` handles GET and POST:
  - GET: loads existing settings or renders an unbound form;
  - POST: validates the form, saves via `save_portal_settings`, adds a success
    message, redirects to `portal-settings`; invalid input re-renders with
    errors;
  - passes `nav_active="settings"` and `page_title="Portal settings"`.

`config/interfaces/http/urls.py`:

- `path("settings/", views.portal_settings, name="portal-settings")`.

`config/interfaces/http/templates/base.html`:

- add a `Settings` navigation item with active state `settings`.

`config/interfaces/http/templates/portal_settings.html`:

- renders the form, CSRF token, field errors, and messages;
- explains that the institution name must match the OpenCost `institution`
  in XML (case-insensitive) and that home currency is used for display.

**Non-goals (future issues):**

- proper currency enum; until then plain text with model/form validation;
- IBIS `Organization` tree and `PortalSettings.home_organization` FK;
- authentication/permissions for the settings page;
- FOLIO credentials and mapping management in the UI (still environment/file).

**Step 4: Verify GREEN**

`uv run pytest tests/unit/portal/test_portal_settings_view.py -v`

---

## Task 22: Add the sync button

**Files:**
- Modify: `config/interfaces/http/views.py`
- Modify: `config/interfaces/http/urls.py`
- Modify: `config/interfaces/http/templates/module_1.html`
- Modify: `config/interfaces/http/templates/base.html`
- Create: `tests/unit/portal/test_sync_button.py`

**Tests:**

- `test__sync_button__success__redirects_with_counts`
- `test__sync_button__form__posts_source_pk`

**Implementation:**

- POST-only view at `/module-1/sync/`;
- loads `Source` by PK;
- creates `SyncSettings.from_env(source_name=source.name)`;
- calls `sync_module1` with `build_module1_xml`;
- catches `SyncInProgress` and generic errors into messages;
- redirects to `module-1`;
- button posts `source_id` for each FOLIO `Source`;
- messages render in the dashboard.

---

## Plan B handoff

Plan B ends after Task 22 (including Task 21a). Plan C now owns:

- end-to-end assertions for `publication` and `contract`;
- publication counts and amount counts;
- contract tags in seeded FOLIO data;
- VAT adjustment seeds and mapping;
- integration CI.

Plan A stays schema-agnostic; extend its baseline seed only if Plan C needs
additional FOLIO records (contract tags, VAT adjustments).

Before handoff:

```bash
uv run pytest -m "not integration"
uv run ruff check .
```

Expected: PASS with no FOLIO instance running.

---

## Deliberately not in Plan B

- `medium`, `scope`, `resource_type`, `mechanism`, `vendor`,
  `access_model`, `quantity`/`unit`, `amounts_reserved`, or
  `cost_type=acquisition`.
- A `resource` entity.
- Invented contract IDs, invented contract end dates, or `local` contract
  primary IDs.
- Gross amounts written as net.
- Live FOLIO capture; fixtures are curated.
- Reservations in the dashboard.
