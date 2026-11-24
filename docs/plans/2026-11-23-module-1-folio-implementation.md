# Module 1: FOLIO → IBIS Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build the Module 1 pipeline that reads acquisition data from FOLIO, maps it to the IBIS `resource` openCost extension, validates the XML, and stores a source-scoped projection in the IBIS portal with a read-only dashboard.

**Architecture:** A Django-free plugin package `ibis_folio/` owns FOLIO access, mapping, and XML generation. The XML is the only interface contract. The portal validates and imports that XML in `config/actions/`, stores it in the `config/data/` app (`Source`, `Import`, `Resource`, `Invoice`, `CostPeriod`, `CostItem`, `Reservation`), and renders one read-only dashboard through `config/readers/` and `config/interfaces/`. Each sync replaces only the rows of its own `Source`; raw XML is retained as import history.

**Tech Stack:** Python 3.14, Django 6.1, PostgreSQL, `httpx`, `xmlschema`, `PyYAML`, pytest, pytest-django.

---

## Preconditions

- Step 0 is already executed: old `config/data/`, `config/actions/`, old tests, fixtures, and the `data` migrations are removed; `settings.py`, `pyproject.toml`, `uv.lock` are back at HEAD.
- `docs/xsd/opencost_ibis.xsd`, `docs/examples/resource-example.xml`, and the design documents are present and must not be modified by this plan.
- FOLIO is only used for two things: (a) a manual, read-only fixture capture; (b) opt-in integration tests against a fresh, disposable stack. Unit tests never touch FOLIO.
- The FOLIO test-stack recipe is outside this plan. Integration tests require `FOLIO_TEST_BASE_URL` and skip when it is absent.
- **First run:** the first sync is started with `manage.py sync_module1`; that creates the `Source`. The dashboard button appears only after a FOLIO `Source` exists.
- **Local FOLIO from inside Docker:** use `http://host.docker.internal:8000` (Kong), not `localhost` — inside the IBIS container `localhost` is the container itself.
- **Mapping file:** `config/ibis-mapping.yaml` exists but is empty. `resource_type` falls back to `other`, `scope` is omitted until institution mappings are added.

## Architecture target (SOLID)

- **`ibis_opencost/` — shared contract.** `vocab.py` and `model.py` hold the
  openCost vocabularies and the contract dataclasses. Neither Django nor httpx.
  Both `ibis_folio` and `config.data` depend on it; the portal must never import
  `ibis_folio`.
- **`ibis_folio/` — FOLIO adapter.** `client.py` (HTTP/auth/pagination),
  `mapping.py`, `snapshot.py`, `writer.py`, `pipeline.py`, `cli.py`, and the
  split mapper package:
  - `mapper/helpers.py` — shared record indexing
  - `mapper/core.py` — inclusion + `map_resources`
  - `mapper/classification.py` — medium, cost type, resource type, scope
  - `mapper/periods.py` — invoice groups, invoices, cost items
  - `mapper/reservations.py` — encumbrances
  - `mapper/__init__.py` — public re-exports (`map_resources`, `cost_type_for`)
- **`config/data/` — Django data app.** Models and migrations only.
  - `models/` — one file per model, re-exported by `models/__init__.py`
  - `migrations/`
- **`config/readers/` — read/projection logic.**
  - `module_1.py` — Module 1 reporting use case returning a DTO
- **`config/actions/` — effectful operations and integration.**
  - `resource_import.py`, `import_validation.py`, `import_normalizer.py`
  - `folio_settings.py`, `folio_ports.py`, `folio_adapter.py`, `folio_sync.py`
- **`config/interfaces/http/`** — thin HTTP adapter: `views.py` renders
  `readers.module_1` DTOs and calls `actions.folio_sync`
- **`config/interfaces/management_commands/`** — management-command interface;
  the command delegates to `actions.folio_sync`
- `config.interfaces.http` stays in `INSTALLED_APPS` because its templates and
  static files use Django's app-directory discovery. For a strict RAPID layout,
  move them to top-level `templates/` and `static/` and remove the app entry.
- **Dependency rule:** `config.data.models`, `config.readers` and
  `config.actions` must not import `config.interfaces`. Only
  `config.actions.folio_adapter` imports `ibis_folio`.
- **Ports:** `folio_sync.sync_module1(settings, *, builder, importer=...,
  lock_factory=...)`; tests pass fakes at those seams instead of monkeypatching
  module globals.

## Conventions

- Run every command from the repository root inside the dev container.
- TDD is mandatory: write the failing test, run it, implement, run it.
- **No git commits.** Do not run `git add` or `git commit`; the user commits at
  the end of the whole implementation. The per-task commit blocks from the
  template are intentionally overridden — ignore them.
- Test names use `test__<given>__<when>__<then>`.
- Unit tests live under `tests/unit/`; integration tests live under `tests/integration/` and carry `@pytest.mark.integration`.
- The plugin must never import Django. The portal may import `ibis_folio`.
- Decimal values are `decimal.Decimal`; dates crossing the plugin boundary are ISO strings.

## Testing discipline (tdd-reference)

- **Test at seams only.** Call the public boundaries: `FolioClient`, `collect`,
  `map_resources`, `write_xml`, `build_resource_xml`, `import_resource_xml`,
  `sync_module1`, Django views and commands. Never call `_`-prefixed helpers
  from tests. Tasks 11–14 show helper implementations, but their tests must
  assert through `map_resources`.
- **One behavior per test.** No `and`/`or` in test names; split. The tests
  listed per task are a backlog — write, verify RED, implement, verify GREEN,
  then move to the next single test.
- **One red at a time.** RED must fail for the expected reason; GREEN must run
  the whole unit suite with pristine output.
- **Doubles only at system boundaries.** Use `httpx.MockTransport` for FOLIO
  and the Django test database for persistence. Do not mock
  `import_resource_xml` or other own internals when testing our orchestration.
- **FIRST + EM.** Unit tests are fast, isolated, deterministic and
  self-validating; integration tests are marked and opt-in.
- **Builders.** The `line()`, `order()` and `snapshot()` factories are the
  initial builder API; move them to `tests/unit/plugin/builders.py` when a
  second module reuses them.
- **Stuck after two attempts:** revert to green, take a smaller step. Learning
  tests are throwaway and never committed.
- **Exceptions:** dependency/configuration/docs tasks (pyproject, settings,
  Zensical) are not TDD subjects; they get a smoke check instead.
- Where a task snippet below still combines concerns (for example
  title/HRID/vendor in one name) or mocks our own service (Task 20), split it or
  substitute the plugin pipeline at the boundary before executing. The snippet
  is a starting point, not a final test.

---

## Phase A — Plugin foundation

### Task 1: Add dependencies and test layout

**Files:**
- Modify: `pyproject.toml`
- Create: `ibis_folio/__init__.py`
- Create: `tests/unit/plugin/test_package.py`

**Step 1: Write the failing test**

```python
import ibis_folio


def test__plugin_package__import__exposes_version():
    assert ibis_folio.__version__ == "0.1.0"
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/plugin/test_package.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'ibis_folio'`.

**Step 3: Add dependencies and minimal package**

Run:

```bash
uv add httpx xmlschema pyyaml
```

Create `ibis_folio/__init__.py`:

```python
"""Django-free FOLIO -> IBIS openCost plugin."""

__version__ = "0.1.0"
```

Append to `pyproject.toml`:

```toml
[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "config.settings"
testpaths = ["tests/unit"]
markers = [
    "integration: requires a fresh FOLIO test stack via FOLIO_TEST_BASE_URL",
]
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/plugin/test_package.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add pyproject.toml uv.lock ibis_folio/__init__.py tests/unit/plugin/test_package.py
git commit -m "build(plugin): add httpx, xmlschema, pyyaml and plugin package skeleton"
```

---

### Task 2: Add vocabularies with XSD parity test

**Files:**
- Create: `ibis_opencost/__init__.py`
- Create: `ibis_opencost/vocab.py`
- Create: `tests/unit/plugin/test_vocab.py`

**Step 1: Write the failing test**

```python
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from ibis_opencost.vocab import (
    CostType,
    IdentifierType,
    InstitutionIdType,
    InstitutionNameType,
    Medium,
    ResourceType,
    Scope,
)

ROOT = Path(__file__).parents[3]
XS = "{http://www.w3.org/2001/XMLSchema}"


def _values(path: Path, simple_type: str) -> set[str]:
    tree = ET.parse(path)
    node = tree.find(f".//{XS}simpleType[@name='{simple_type}']")
    assert node is not None, simple_type
    return {
        enumeration.attrib["value"]
        for enumeration in node.findall(f"{XS}restriction/{XS}enumeration")
    }


@pytest.mark.parametrize(
    ("enum", "simple_type", "schema"),
    [
        (ResourceType, "resource_type_vocab", "opencost_ibis.xsd"),
        (Medium, "resource_medium_vocab", "opencost_ibis.xsd"),
        (Scope, "resource_scope_vocab", "opencost_ibis.xsd"),
        (IdentifierType, "resource_identifier_vocab", "opencost_ibis.xsd"),
        (CostType, "resource_cost_type_vocab", "opencost_ibis.xsd"),
        (InstitutionNameType, "institution_name_type_vocab", "opencost_types.xsd"),
        (InstitutionIdType, "institution_id_type_vocab", "opencost_types.xsd"),
    ],
)
def test__vocab__matches_xsd_enum(enum, simple_type, schema):
    assert {item.value for item in enum} == _values(
        ROOT / "docs" / "xsd" / schema, simple_type
    )
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/plugin/test_vocab.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'ibis_folio.vocab'`.

**Step 3: Implement the vocabularies**

```python
from enum import StrEnum


class ResourceType(StrEnum):
    BOOK = "book"
    JOURNAL = "journal"
    DATABASE = "database"
    AGGREGATOR = "aggregator"
    AV_MEDIUM = "av-medium"
    NEWSPAPER = "newspaper"
    LOOSE_LEAF = "loose-leaf"
    MICROFORM = "microform"
    CONSUMABLE = "consumable"
    SERVICE = "service"
    OTHER = "other"


class Medium(StrEnum):
    PRINT = "print"
    ELECTRONIC = "electronic"
    PRINT_AND_ELECTRONIC = "print and electronic"
    OTHER = "other"


class Scope(StrEnum):
    LOCAL = "local"
    CONSORTIAL = "consortial"


class IdentifierType(StrEnum):
    ISBN = "isbn"
    ISSN = "issn"
    EZB = "ezb"
    DOI = "doi"
    LOCAL = "local"
    OTHER = "other"


class CostType(StrEnum):
    ONE_OFF_PURCHASE = "one-off purchase"
    SINGLE_LICENSE = "single license"
    PACKAGE_PURCHASE = "package purchase"
    PACKAGE_LICENSE = "package license"
    SUBSCRIPTION = "subscription"
    PAY_PER_VIEW = "pay-per-view"
    PLEDGE = "pledge"
    PERSONAL_LICENSE = "personal license"
    SERVICE_FEE = "service fee"
    LUMP_SUM = "lump sum"
    OTHER = "other"


class InstitutionNameType(StrEnum):
    FULL = "full"
    SHORT = "short"


class InstitutionIdType(StrEnum):
    ROR = "ror"
    ISNI = "isni"
    RINGGOLD = "ringgold"
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/plugin/test_vocab.py -v`

Expected: PASS for all parameterized cases.

**Step 5: Stop — do not commit**

```bash
git add ibis_opencost/__init__.py ibis_opencost/vocab.py \
  tests/unit/plugin/test_vocab.py
git commit -m "feat(plugin): add openCost vocabularies with XSD parity test"
```

---

### Task 3: Add plugin domain dataclasses

**Files:**
- Create: `ibis_opencost/model.py`
- Create: `tests/unit/plugin/test_model.py`

**Step 1: Write the failing test**

```python
import pytest

from ibis_opencost.model import Institution
from ibis_opencost.vocab import InstitutionNameType


def test__institution__blank_name__raises():
    with pytest.raises(ValueError, match="institution name"):
        Institution(name="  ", name_type=InstitutionNameType.FULL)
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/plugin/test_model.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement the dataclasses**

```python
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ibis_opencost.vocab import (
    CostType,
    IdentifierType,
    InstitutionIdType,
    InstitutionNameType,
    Medium,
    ResourceType,
    Scope,
)


@dataclass(frozen=True)
class Institution:
    name: str
    name_type: InstitutionNameType = InstitutionNameType.FULL
    id_value: str | None = None
    id_type: InstitutionIdType | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("institution name must not be empty")
        if (self.id_value is None) != (self.id_type is None):
            raise ValueError("institution id value and type must be set together")


@dataclass(frozen=True)
class Identifier:
    value: str
    type: IdentifierType


@dataclass(frozen=True)
class AmountPaid:
    currency: str
    amount: Decimal
    cost_type: CostType
    vat: Decimal | None = None


@dataclass(frozen=True)
class InvoiceData:
    number: str | None
    creditor: str | None
    currency: str
    invoice_date: str
    paid_date: str | None
    amount_invoice: Decimal | None
    amounts_paid: tuple[AmountPaid, ...]


@dataclass(frozen=True)
class CostPeriodData:
    group_id: str
    period_from: str
    period_to: str
    invoices: tuple[InvoiceData, ...] = ()


@dataclass(frozen=True)
class AmountReserved:
    currency: str
    amount: Decimal
    cost_type: CostType
    fiscal_year: str | None = None


@dataclass(frozen=True)
class ResourceData:
    name: str
    resource_type: ResourceType
    medium: Medium
    institution: Institution
    identifiers: tuple[Identifier, ...] = ()
    scope: Scope | None = None
    vendor: str | None = None
    cost_periods: tuple[CostPeriodData, ...] = ()
    amounts_reserved: tuple[AmountReserved, ...] = ()
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/plugin/test_model.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_opencost/model.py tests/unit/plugin/test_model.py
git commit -m "feat(plugin): add immutable domain dataclasses"
```

---

### Task 4: Implement FOLIO login

**Files:**
- Create: `ibis_folio/config.py`
- Create: `ibis_folio/client.py`
- Create: `tests/unit/plugin/test_client_auth.py`

**Step 1: Write the failing test**

```python
import httpx

from ibis_folio.client import FolioClient
from ibis_folio.config import FolioConfig

CONFIG = FolioConfig(
    base_url="http://folio.test",
    tenant="diku",
    username="diku_admin",
    password="admin",
)


def test__login__reads_okapi_token_from_body():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/authn/login"
        assert request.headers["x-okapi-tenant"] == "diku"
        appear = request.read().decode()
        assert "diku_admin" in appear
        return httpx.Response(200, json={"okapiToken": "token-1"})

    client = FolioClient(CONFIG, transport=httpx.MockTransport(handler))

    client.login()

    assert client.token == "token-1"
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/plugin/test_client_auth.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement config and login**

`ibis_folio/config.py`:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class FolioConfig:
    base_url: str
    tenant: str
    username: str
    password: str
    page_size: int = 100
    connect_timeout: float = 10.0
    read_timeout: float = 30.0
```

`ibis_folio/client.py`:

```python
from __future__ import annotations

import httpx

from .config import FolioConfig


class FolioClient:
    def __init__(self, config: FolioConfig, transport: httpx.BaseTransport | None = None):
        self.config = config
        self._client = httpx.Client(
            base_url=config.base_url.rstrip("/"),
            timeout=httpx.Timeout(config.read_timeout, connect=config.connect_timeout),
            transport=transport,
        )
        self.token: str | None = None

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "FolioClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def login(self) -> None:
        response = self._client.post(
            "/authn/login",
            json={"username": self.config.username, "password": self.config.password},
            headers={"x-okapi-tenant": self.config.tenant},
        )
        response.raise_for_status()
        self.token = response.json()["okapiToken"]

    def _headers(self) -> dict[str, str]:
        if self.token is None:
            self.login()
        return {
            "x-okapi-tenant": self.config.tenant,
            "Authorization": f"Bearer {self.token}",
        }
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/plugin/test_client_auth.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/config.py ibis_folio/client.py tests/unit/plugin/test_client_auth.py
git commit -m "feat(plugin): add FOLIO client login"
```

---

### Task 5: Add 401 relogin and pagination

**Files:**
- Modify: `ibis_folio/client.py`
- Create: `tests/unit/plugin/test_client_pagination.py`

**Step 1: Write the failing tests**

```python
import httpx
import pytest

from ibis_folio.client import FolioClient
from ibis_folio.config import FolioConfig

CONFIG = FolioConfig(
    base_url="http://folio.test",
    tenant="diku",
    username="u",
    password="p",
    page_size=2,
)


def test__request__unauthorized__relogins_and_retries_once():
    calls: list[str] = []
    get_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal get_calls
        if request.url.path == "/authn/login":
            calls.append("login")
            return httpx.Response(200, json={"okapiToken": "fresh"})
        get_calls += 1
        calls.append("get")
        if get_calls == 1:
            return httpx.Response(401)
        return httpx.Response(200, json={"ok": True})

    client = FolioClient(CONFIG, transport=httpx.MockTransport(handler))

    assert client.request("GET", "/orders/order-lines").json() == {"ok": True}
    assert calls == ["get", "login", "get"]


def test__get_all__pages_dedupes_and_warns_on_missing_records():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/authn/login":
            return httpx.Response(200, json={"okapiToken": "t"})
        offset = int(request.url.params["offset"])
        pages = {
            0: [{"id": "a"}, {"id": "b"}],
            2: [{"id": "b"}, {"id": "c"}],
            4: [{"id": "d"}],
        }
        return httpx.Response(
            200,
            json={"totalRecords": 10, "poLines": pages[offset]},
        )

    client = FolioClient(CONFIG, transport=httpx.MockTransport(handler))

    records, warnings = client.get_all("/orders/order-lines", "poLines")

    assert [record["id"] for record in records] == ["a", "b", "c", "d"]
    assert warnings == ["/orders/order-lines: collected 4 of 10 records"]
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/plugin/test_client_pagination.py -v`

Expected: FAIL with `AttributeError: 'FolioClient' object has no attribute 'request'`.

**Step 3: Implement request and get_all**

```python
    def request(self, method: str, path: str, **kwargs: object) -> httpx.Response:
        response = self._client.request(method, path, headers=self._headers(), **kwargs)
        if response.status_code == 401:
            self.login()
            response = self._client.request(
                method, path, headers=self._headers(), **kwargs
            )
        response.raise_for_status()
        return response

    def get_all(
        self,
        path: str,
        collection_key: str,
        query: str | None = None,
        page_size: int | None = None,
        sort_by_id: bool = True,
    ) -> tuple[list[dict], list[str]]:
        size = page_size or self.config.page_size
        records: dict[str, dict] = {}
        warnings: list[str] = []
        total = 0
        offset = 0

        while True:
            params: dict[str, object] = {"limit": size, "offset": offset}
            if sort_by_id:
                params["sortBy"] = "id asc"
            if query:
                params["query"] = query
            payload = self.request("GET", path, params=params).json()
            total = int(payload.get("totalRecords", 0))
            page = payload.get(collection_key, [])
            for record in page:
                records[record["id"]] = record
            offset += len(page)
            if len(page) < size:
                break

        if len(records) < total:
            warnings.append(f"{path}: collected {len(records)} of {total} records")
        return list(records.values()), warnings
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/plugin/test_client_pagination.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/client.py tests/unit/plugin/test_client_pagination.py
git commit -m "feat(plugin): add 401 relogin and offset pagination"
```

### Task 6: Add institution mapping configuration

**Files:**
- Create: `ibis_folio/mapping.py`
- Create: `config/ibis-mapping.yaml`
- Create: `tests/unit/plugin/test_mapping.py`

**Step 1: Write the failing tests**

```python
from pathlib import Path

import pytest

from ibis_folio.mapping import MappingConfig

YAML = """
resource_type:
  statistical_code:
    DATABASE: database
  material_type:
    "  Buch  ": book
scope:
  fund_codes:
    KONSORT: consortial
"""


def test__mapping__normalizes_keys_and_reads_targets(tmp_path: Path):
    path = tmp_path / "mapping.yaml"
    path.write_text(YAML, encoding="utf-8")

    mapping = MappingConfig.load(path)

    assert mapping.lookup("resource_type", "material_type", "buch") == "book"
    assert mapping.lookup("scope", "fund_codes", "konsort") == "consortial"


def test__mapping__unknown_target__raises(tmp_path: Path):
    path = tmp_path / "mapping.yaml"
    path.write_text("resource_type:\n  material_type:\n    Buch: nope\n", encoding="utf-8")

    with pytest.raises(ValueError, match="invalid resource_type target"):
        MappingConfig.load(path)
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/plugin/test_mapping.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement the loader**

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from ibis_opencost.vocab import ResourceType, Scope

RESOURCE_TYPE_LEVELS = {
    "statistical_code",
    "mode_of_issuance",
    "instance_type",
    "material_type",
}
SCOPE_LEVELS = {"fund_codes", "acquisition_units"}


def _normalize(value: str) -> str:
    return value.strip().casefold()


def _section(
    raw: dict,
    name: str,
    allowed_levels: set[str],
    allowed_targets: set[str],
) -> dict[str, dict[str, str]]:
    section = raw.get(name, {}) or {}
    if not isinstance(section, dict):
        raise ValueError(f"{name} must be a mapping")
    result: dict[str, dict[str, str]] = {}
    for level, entries in section.items():
        if level not in allowed_levels:
            raise ValueError(f"unknown {name} level: {level}")
        if not isinstance(entries, dict):
            raise ValueError(f"{name}.{level} must be a mapping")
        result[level] = {}
        for source_value, target in entries.items():
            if target not in allowed_targets:
                raise ValueError(f"invalid {name} target: {target}")
            result[level][_normalize(str(source_value))] = str(target)
    return result


@dataclass(frozen=True)
class MappingConfig:
    resource_type: dict[str, dict[str, str]]
    scope: dict[str, dict[str, str]]

    @classmethod
    def load(cls, path: Path) -> "MappingConfig":
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return cls(
            resource_type=_section(
                raw,
                "resource_type",
                RESOURCE_TYPE_LEVELS,
                {item.value for item in ResourceType},
            ),
            scope=_section(raw, "scope", SCOPE_LEVELS, {item.value for item in Scope}),
        )

    def lookup(self, section: str, level: str, value: str) -> str | None:
        return getattr(self, section).get(level, {}).get(_normalize(value))
```

Create `config/ibis-mapping.yaml` with an empty but valid mapping:

```yaml
resource_type: {}
scope: {}
```

This default is deliberate: without institution-specific mappings, unknown
values fall back to `other` / omitted instead of guessing.

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/plugin/test_mapping.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/mapping.py tests/unit/plugin/test_mapping.py
git commit -m "feat(plugin): add validated institution mapping configuration"
```

---

### Task 7: Add endpoint catalog and fixture capture

**Files:**
- Create: `ibis_folio/endpoints.py`
- Create: `scripts/capture_folio_fixtures.py`
- Create: `tests/unit/plugin/test_capture.py`
- Create: `tests/fixtures/folio/README.md`

**Step 1: Write the failing test**

```python
import json
from pathlib import Path

from ibis_folio.capture import capture_fixtures


class FakeClient:
    def get_all(self, path, collection_key, query=None):
        return ([{"id": "1", "value": "x"}], [])


def test__capture__writes_collection_files(tmp_path: Path):
    manifest = capture_fixtures(FakeClient(), tmp_path)

    payload = json.loads((tmp_path / "order_lines.json").read_text())
    assert payload["poLines"] == [{"id": "1", "value": "x"}]
    assert manifest["order_lines"]["count"] == 1
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/plugin/test_capture.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement catalog and capture**

`ibis_folio/endpoints.py`:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Collection:
    name: str
    path: str
    key: str
    query: str | None = None


COLLECTIONS = (
    Collection("order_lines", "/orders/order-lines", "poLines"),
    Collection("composite_orders", "/orders/composite-orders", "purchaseOrders"),
    Collection("organizations", "/organizations/organizations", "organizations"),
    Collection("invoices", "/invoice/invoices", "invoices"),
    Collection("invoice_lines", "/invoice/invoice-lines", "invoiceLines"),
    Collection(
        "encumbrances",
        "/finance/transactions",
        "transactions",
        'transactionType=="Encumbrance"',
    ),
    Collection("instances", "/inventory/instances", "instances"),
    Collection(
        "acquisition_methods",
        "/orders/acquisition-methods",
        "acquisitionMethods",
    ),
    Collection("material_types", "/material-types", "mtypes"),
    Collection("instance_types", "/instance-types", "instanceTypes"),
    Collection("modes_of_issuance", "/modes-of-issuance", "issuanceModes"),
    Collection("statistical_codes", "/statistical-codes", "statisticalCodes"),
    Collection(
        "acquisition_units",
        "/acquisitions-units/units",
        "acquisitionsUnits",
    ),
    Collection("fiscal_years", "/finance/fiscal-years", "fiscalYears"),
)
```

`ibis_folio/capture.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from .endpoints import COLLECTIONS


def capture_fixtures(client, output_dir: Path) -> dict[str, dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict] = {}
    for collection in COLLECTIONS:
        records, warnings = client.get_all(
            collection.path, collection.key, query=collection.query
        )
        payload = {collection.key: records, "totalRecords": len(records)}
        (output_dir / f"{collection.name}.json").write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        manifest[collection.name] = {"count": len(records), "warnings": warnings}
    (output_dir / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest
```

`scripts/capture_folio_fixtures.py`:

```python
"""Capture read-only FOLIO responses as test fixtures.

Usage:
    FOLIO_BASE_URL=... FOLIO_TENANT=diku FOLIO_USERNAME=... FOLIO_PASSWORD=... \
    uv run python scripts/capture_folio_fixtures.py
"""

from __future__ import annotations

import os
from pathlib import Path

from ibis_folio.capture import capture_fixtures
from ibis_folio.client import FolioClient
from ibis_folio.config import FolioConfig

OUTPUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "folio"


def main() -> None:
    config = FolioConfig(
        base_url=os.environ["FOLIO_BASE_URL"],
        tenant=os.environ.get("FOLIO_TENANT", "diku"),
        username=os.environ["FOLIO_USERNAME"],
        password=os.environ["FOLIO_PASSWORD"],
    )
    with FolioClient(config) as client:
        manifest = capture_fixtures(client, OUTPUT)
    for name, result in manifest.items():
        print(f"{name}: {result['count']} records")
        for warning in result["warnings"]:
            print(f"  warning: {warning}")


if __name__ == "__main__":
    main()
```

`tests/fixtures/folio/README.md`:

```markdown
# FOLIO fixtures

Captured read-only from the local FOLIO/Eureka test instance.

- Capture command: see `scripts/capture_folio_fixtures.py`.
- Capture uses GET requests only.
- Refresh fixtures deliberately when the FOLIO version or tenant data changes.
- `MANIFEST.json` records record counts and pagination warnings at capture time.
```

**Step 4: Run test and capture fixtures**

Run: `uv run pytest tests/unit/plugin/test_capture.py -v`

Expected: PASS.

Then capture the real fixtures once (read-only):

```bash
FOLIO_BASE_URL=http://localhost:8000 FOLIO_TENANT=diku \
FOLIO_USERNAME=diku_admin FOLIO_PASSWORD=admin \
uv run python scripts/capture_folio_fixtures.py
```

Expected: files under `tests/fixtures/folio/` including `order_lines.json`, `invoice_lines.json`, `encumbrances.json`, `fiscal_years.json`.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/endpoints.py ibis_folio/capture.py scripts/capture_folio_fixtures.py \
  tests/unit/plugin/test_capture.py tests/fixtures/folio
git commit -m "test(fixtures): capture real FOLIO responses for mapping tests"
```

---

### Task 8: Implement the XML writer with schema validation

**Files:**
- Create: `ibis_folio/writer.py`
- Create: `tests/unit/plugin/test_writer.py`

**Step 1: Write the failing tests**

```python
from decimal import Decimal
from pathlib import Path

import pytest
import xmlschema

from ibis_opencost.model import (
    AmountPaid,
    AmountReserved,
    CostPeriodData,
    Identifier,
    Institution,
    InvoiceData,
    ResourceData,
)
from ibis_opencost.vocab import CostType, IdentifierType, Medium, ResourceType
from ibis_folio.writer import XmlValidationError, write_xml

ROOT = Path(__file__).parents[3]
XSD = ROOT / "docs" / "xsd" / "opencost_ibis.xsd"


def resource(**overrides):
    values = dict(
        name="Book A",
        resource_type=ResourceType.BOOK,
        medium=Medium.PRINT,
        institution=Institution(name="Example Library"),
        identifiers=(Identifier(value="978-3-11-1", type=IdentifierType.ISBN),),
        vendor="De Gruyter",
        cost_periods=(
            CostPeriodData(
                group_id="FY2026",
                period_from="2026-01-01",
                period_to="2026-12-31",
                invoices=(
                    InvoiceData(
                        number="10000",
                        creditor="De Gruyter",
                        currency="EUR",
                        invoice_date="2026-02-01",
                        paid_date="2026-02-05",
                        amount_invoice=Decimal("120.00"),
                        amounts_paid=(
                            AmountPaid(
                                currency="EUR",
                                amount=Decimal("120.00"),
                                cost_type=CostType.ONE_OFF_PURCHASE,
                            ),
                        ),
                    ),
                ),
            ),
        ),
        amounts_reserved=(
            AmountReserved(
                currency="USD",
                amount=Decimal("50.00"),
                cost_type=CostType.SUBSCRIPTION,
                fiscal_year="FY2026",
            ),
        ),
    )
    values.update(overrides)
    return ResourceData(**values)


def test__write_xml__sample_resource__validates_against_xsd():
    raw = write_xml([resource()], XSD)

    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())


def test__write_xml__invalid_currency__raises():
    invalid = resource(
        amounts_reserved=(
            AmountReserved(
                currency="usd",
                amount=Decimal("1"),
                cost_type=CostType.OTHER,
            ),
        )
    )

    with pytest.raises(XmlValidationError, match="currency"):
        write_xml([invalid], XSD)
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/plugin/test_writer.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement the writer**

```python
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

import xmlschema

from ibis_opencost.model import (
    AmountPaid,
    AmountReserved,
    CostPeriodData,
    Identifier,
    Institution,
    InvoiceData,
    ResourceData,
)

NS = "https://opencost.de"
ET.register_namespace("", NS)


class XmlValidationError(ValueError):
    pass


def _q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def _text(parent: ET.Element, tag: str, value: object) -> ET.Element:
    child = ET.SubElement(parent, _q(tag))
    child.text = str(value)
    return child


def _decimal(value: Decimal) -> str:
    return format(value, "f")


def _append_identifier(parent: ET.Element, identifier: Identifier) -> None:
    node = ET.SubElement(parent, _q("identifier"))
    _text(node, "value", identifier.value)
    _text(node, "type", identifier.type.value)


def _append_institution(parent: ET.Element, institution: Institution) -> None:
    node = ET.SubElement(parent, _q("institution"))
    name = ET.SubElement(node, _q("name"))
    _text(name, "value", institution.name)
    _text(name, "type", institution.name_type.value)
    if institution.id_value is not None and institution.id_type is not None:
        identifier = ET.SubElement(node, _q("id"))
        _text(identifier, "value", institution.id_value)
        _text(identifier, "type", institution.id_type.value)


def _append_amount_paid(parent: ET.Element, amount: AmountPaid) -> None:
    node = ET.SubElement(parent, _q("amount_paid"))
    _text(node, "currency", amount.currency)
    _text(node, "amount", _decimal(amount.amount))
    _text(node, "cost_type", amount.cost_type.value)
    if amount.vat is not None:
        _text(node, "vat", _decimal(amount.vat))


def _append_invoice(parent: ET.Element, invoice: InvoiceData) -> None:
    node = ET.SubElement(parent, _q("invoice"))
    if invoice.amount_invoice is not None:
        amount_invoice = ET.SubElement(node, _q("amount_invoice"))
        _text(amount_invoice, "currency", invoice.currency)
        _text(amount_invoice, "amount", _decimal(invoice.amount_invoice))
    if invoice.number:
        _text(node, "invoice_number", invoice.number)
    if invoice.creditor:
        _text(node, "creditor", invoice.creditor)
    dates = ET.SubElement(node, _q("dates"))
    _text(dates, "invoice", invoice.invoice_date)
    if invoice.paid_date:
        _text(dates, "paid", invoice.paid_date)
    amounts_paid = ET.SubElement(node, _q("amounts_paid"))
    for amount in invoice.amounts_paid:
        _append_amount_paid(amounts_paid, amount)


def _append_period(parent: ET.Element, period: CostPeriodData) -> None:
    node = ET.SubElement(parent, _q("invoice_group"))
    _text(node, "group_id", period.group_id)
    dates = ET.SubElement(node, _q("invoices_period"))
    _text(dates, "from", period.period_from)
    _text(dates, "to", period.period_to)
    for invoice in period.invoices:
        _append_invoice(node, invoice)


def _append_resource(root: ET.Element, resource: ResourceData) -> None:
    node = ET.SubElement(root, _q("resource"))
    _text(node, "resource_name", resource.name)
    if resource.identifiers:
        identifiers = ET.SubElement(node, _q("resource_identifiers"))
        for identifier in resource.identifiers:
            _append_identifier(identifiers, identifier)
    _text(node, "resource_type", resource.resource_type.value)
    _text(node, "medium", resource.medium.value)
    if resource.scope is not None:
        _text(node, "scope", resource.scope.value)
    if resource.vendor:
        _text(node, "vendor", resource.vendor)
    _append_institution(node, resource.institution)
    cost_data = ET.SubElement(node, _q("cost_data"))
    for period in resource.cost_periods:
        _append_period(cost_data, period)
    if resource.amounts_reserved:
        reserved = ET.SubElement(node, _q("amounts_reserved"))
        for amount in resource.amounts_reserved:
            item = ET.SubElement(reserved, _q("amount_reserved"))
            _text(item, "currency", amount.currency)
            _text(item, "amount", _decimal(amount.amount))
            _text(item, "cost_type", amount.cost_type.value)
            if amount.fiscal_year:
                _text(item, "fiscal_year", amount.fiscal_year)


def write_xml(resources: list[ResourceData], schema_path: Path) -> bytes:
    root = ET.Element(_q("data"))
    for resource in resources:
        _append_resource(root, resource)
    raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    schema = xmlschema.XMLSchema(str(schema_path))
    errors = [str(error.reason) for error in schema.iter_errors(raw.decode("utf-8"))]
    if errors:
        raise XmlValidationError("; ".join(errors[:5]))
    return raw
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/plugin/test_writer.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/writer.py tests/unit/plugin/test_writer.py
git commit -m "feat(plugin): write and validate openCost resource XML"
```

### Task 9: Collect a FOLIO snapshot in bulk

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

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/plugin/test_snapshot.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement the snapshot collector**

```python
from __future__ import annotations

from dataclasses import dataclass

from .endpoints import COLLECTIONS


@dataclass(frozen=True)
class FolioSnapshot:
    order_lines: tuple[dict, ...] = ()
    composite_orders: tuple[dict, ...] = ()
    organizations: tuple[dict, ...] = ()
    invoices: tuple[dict, ...] = ()
    invoice_lines: tuple[dict, ...] = ()
    encumbrances: tuple[dict, ...] = ()
    instances: tuple[dict, ...] = ()
    acquisition_methods: tuple[dict, ...] = ()
    material_types: tuple[dict, ...] = ()
    instance_types: tuple[dict, ...] = ()
    modes_of_issuance: tuple[dict, ...] = ()
    statistical_codes: tuple[dict, ...] = ()
    acquisition_units: tuple[dict, ...] = ()
    fiscal_years: tuple[dict, ...] = ()
    warnings: tuple[str, ...] = ()


def collect(client) -> FolioSnapshot:
    buckets: dict[str, tuple[dict, ...]] = {}
    warnings: list[str] = []
    for collection in COLLECTIONS:
        records, collection_warnings = client.get_all(
            collection.path, collection.key, query=collection.query
        )
        buckets[collection.name] = tuple(records)
        warnings.extend(collection_warnings)
    return FolioSnapshot(**buckets, warnings=tuple(warnings))
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/plugin/test_snapshot.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/snapshot.py tests/unit/plugin/test_snapshot.py
git commit -m "feat(plugin): collect one paginated FOLIO snapshot"
```

---

### Task 10: Map inclusion and identity fields

**Files:**
- Create: `ibis_folio/mapper/__init__.py`
- Create: `ibis_folio/mapper/helpers.py`
- Create: `ibis_folio/mapper/core.py`
- Create: `tests/unit/plugin/test_mapper_identity.py`

**Step 1: Write the failing tests**

```python
from ibis_folio.mapper import map_resources
from ibis_folio.mapping import MappingConfig
from ibis_opencost.model import Institution
from ibis_folio.snapshot import FolioSnapshot
from ibis_opencost.vocab import IdentifierType, ResourceType

MAPPING = MappingConfig(resource_type={}, scope={})
INSTITUTION = Institution(name="Example Library")


def line(**overrides):
    value = {
        "id": "line-1",
        "purchaseOrderId": "order-1",
        "poLineNumber": "10000-1",
        "titleOrPackage": "Book A",
        "details": {"productIds": [{"productId": "978-3", "productIdType": "ISBN"}]},
        "tags": {"tagList": []},
    }
    value.update(overrides)
    return value


def order(**overrides):
    value = {"id": "order-1", "approved": True, "vendor": "org-1"}
    value.update(overrides)
    return value


def snapshot(**overrides):
    values = dict(
        order_lines=(line(),),
        composite_orders=(order(),),
        organizations=({"id": "org-1", "name": "De Gruyter"},),
        instances=(
            {
                "id": "instance-1",
                "title": "Instance title",
                "hrid": "in00000000004",
                "identifiers": [],
            },
        ),
    )
    values.update(overrides)
    return FolioSnapshot(**values)


def test__map__approved_line__is_included():
    resources, _ = map_resources(snapshot(), MAPPING, INSTITUTION)

    assert len(resources) == 1
    assert resources[0].name == "Book A"
    assert resources[0].resource_type is ResourceType.OTHER
    assert resources[0].institution == INSTITUTION


def test__map__unapproved_line_without_cost_fact__is_excluded():
    resources, _ = map_resources(
        snapshot(composite_orders=(order(approved=False),)), MAPPING, INSTITUTION
    )

    assert resources == []


def test__map__unapproved_line_with_paid_invoice__is_included():
    resources, _ = map_resources(
        snapshot(
            composite_orders=(order(approved=False),),
            invoices=({"id": "invoice-1", "status": "Paid", "vendorId": "org-1"},),
            invoice_lines=(
                {"id": "invoice-line-1", "invoiceId": "invoice-1", "poLineId": "line-1"},
            ),
        ),
        MAPPING,
        INSTITUTION,
    )

    assert len(resources) == 1


def test__map__unapproved_line_with_reservation__is_included():
    resources, _ = map_resources(
        snapshot(
            composite_orders=(order(approved=False),),
            encumbrances=(
                {
                    "id": "enc-1",
                    "transactionType": "Encumbrance",
                    "encumbrance": {"status": "Unreleased", "sourcePoLineId": "line-1"},
                },
            ),
        ),
        MAPPING,
        INSTITUTION,
    )

    assert len(resources) == 1


def test__map__title_fallback_hr_id_and_vendor():
    resources, _ = map_resources(
        snapshot(
            order_lines=(
                line(
                    titleOrPackage="",
                    instanceId="instance-1",
                    details={"productIds": []},
                ),
            ),
        ),
        MAPPING,
        INSTITUTION,
    )

    resource = resources[0]
    assert resource.name == "Instance title"
    assert IdentifierType.LOCAL in {identifier.type for identifier in resource.identifiers}
    assert resource.vendor == "De Gruyter"
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/plugin/test_mapper_identity.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement helpers, core and package exports**

`ibis_folio/mapper/helpers.py`:

```python
def _index(records) -> dict[str, dict]:
    return {record["id"]: record for record in records}
```

`ibis_folio/mapper/core.py`:

```python
from __future__ import annotations

from ibis_opencost.model import Identifier, Institution, ResourceData
from .helpers import _index
from .snapshot import FolioSnapshot
from ibis_opencost.vocab import IdentifierType, Medium, ResourceType

IDENTIFIER_TYPES = {
    "isbn": IdentifierType.ISBN,
    "issn": IdentifierType.ISSN,
    "ezb": IdentifierType.EZB,
    "doi": IdentifierType.DOI,
    "local": IdentifierType.LOCAL,
}


def _paid_invoice_lines(snapshot: FolioSnapshot) -> dict[str, list[dict]]:
    invoices = _index(snapshot.invoices)
    grouped: dict[str, list[dict]] = {}
    for invoice_line in snapshot.invoice_lines:
        invoice = invoices.get(invoice_line.get("invoiceId"))
        if invoice is None or invoice.get("status") != "Paid":
            continue
        grouped.setdefault(invoice_line["poLineId"], []).append(invoice_line)
    return grouped


def _encumbrances_by_line(snapshot: FolioSnapshot) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    for transaction in snapshot.encumbrances:
        encumbrance = transaction.get("encumbrance") or {}
        po_line_id = encumbrance.get("sourcePoLineId")
        if po_line_id:
            grouped.setdefault(po_line_id, []).append(transaction)
    return grouped


def _name(line: dict, instance: dict) -> str:
    for value in (line.get("titleOrPackage"), instance.get("title")):
        if value and value.strip():
            return value.strip()
    return f"Untitled ({line.get('poLineNumber', '?')})"


def _identifiers(line: dict, instance: dict) -> tuple[Identifier, ...]:
    raw: list[tuple[str | None, str | None]] = [
        (item.get("productId"), item.get("productIdType"))
        for item in (line.get("details") or {}).get("productIds", [])
    ]
    raw.extend(
        (item.get("value"), item.get("type"))
        for item in instance.get("identifiers", [])
    )
    if instance.get("hrid"):
        raw.append((instance["hrid"], "local"))

    seen: dict[tuple[str, IdentifierType], Identifier] = {}
    for value, type_name in raw:
        if not value:
            continue
        identifier_type = IDENTIFIER_TYPES.get(
            (type_name or "").strip().casefold(), IdentifierType.OTHER
        )
        seen[(value.strip(), identifier_type)] = Identifier(
            value=value.strip(), type=identifier_type
        )
    return tuple(seen.values())


def _vendor(order: dict, organizations: dict[str, dict]) -> str | None:
    organization = organizations.get(order.get("vendor"))
    if organization is None:
        return None
    name = organization.get("name")
    return name.strip() if name else None


def map_resources(
    snapshot: FolioSnapshot,
    mapping,
    institution: Institution,
) -> tuple[list[ResourceData], list[str]]:
    orders = _index(snapshot.composite_orders)
    organizations = _index(snapshot.organizations)
    instances = _index(snapshot.instances)
    paid_lines = _paid_invoice_lines(snapshot)
    encumbrances = _encumbrances_by_line(snapshot)
    resources: list[ResourceData] = []
    warnings: list[str] = []

    for line in snapshot.order_lines:
        order = orders.get(line.get("purchaseOrderId"), {})
        paid = paid_lines.get(line["id"], [])
        reserved = encumbrances.get(line["id"], [])
        has_reservation = any(
            (transaction.get("encumbrance") or {}).get("status") == "Unreleased"
            for transaction in reserved
        )
        if not (order.get("approved") or paid or has_reservation):
            continue
        instance = instances.get(line.get("instanceId"), {})
        resources.append(
            ResourceData(
                name=_name(line, instance),
                identifiers=_identifiers(line, instance),
                resource_type=ResourceType.OTHER,
                medium=Medium.OTHER,
                scope=None,
                vendor=_vendor(order, organizations),
                institution=institution,
                cost_periods=(),
                amounts_reserved=(),
            )
        )

    return resources, warnings
```

`ibis_folio/mapper/__init__.py`:

```python
from .core import map_resources

__all__ = ["map_resources"]
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/plugin/test_mapper_identity.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/mapper/__init__.py ibis_folio/mapper/core.py \
  tests/unit/plugin/test_mapper_identity.py
git commit -m "feat(mapper): include cost facts and map resource identity"
```

---

### Task 11: Map medium and cost type

**Files:**
- Create: `ibis_folio/mapper/classification.py`
- Create: `tests/unit/plugin/test_mapper_cost_type.py`

**Step 1: Write the failing tests**

```python
import pytest

from ibis_folio.mapper import cost_type_for, map_resources
from ibis_folio.mapping import MappingConfig
from ibis_opencost.model import Institution
from ibis_folio.snapshot import FolioSnapshot
from ibis_opencost.vocab import CostType, Medium

INSTITUTION = Institution(name="Example Library")
MAPPING = MappingConfig(resource_type={}, scope={})
METHODS = (
    {"id": "m-purchase", "value": "Purchase"},
    {"id": "m-dda", "value": "Demand Driven Acquisitions (DDA)"},
    {"id": "m-unknown", "value": "Mystery"},
)


def build_snapshot(
    order_format="Physical Resource",
    method="m-purchase",
    order_type="One-Time",
    is_package=False,
    tags=(),
):
    return FolioSnapshot(
        order_lines=(
            {
                "id": "line-1",
                "purchaseOrderId": "order-1",
                "poLineNumber": "10000-1",
                "titleOrPackage": "Book A",
                "orderFormat": order_format,
                "acquisitionMethod": method,
                "isPackage": is_package,
                "details": {"productIds": []},
                "tags": {"tagList": list(tags)},
            },
        ),
        composite_orders=(
            {
                "id": "order-1",
                "approved": True,
                "orderType": order_type,
                "approvalDate": "2026-01-10T00:00:00.000+00:00",
                "vendor": "org-1",
            },
        ),
        organizations=({"id": "org-1", "name": "De Gruyter"},),
        invoices=(
            {
                "id": "invoice-1",
                "folioInvoiceNo": "10000",
                "status": "Paid",
                "vendorId": "org-1",
                "currency": "EUR",
                "invoiceDate": "2026-02-01T00:00:00.000+00:00",
                "paymentDate": "2026-02-05T00:00:00.000+00:00",
                "fiscalYearId": "fy-2026",
            },
        ),
        invoice_lines=(
            {
                "id": "invoice-line-1",
                "invoiceId": "invoice-1",
                "poLineId": "line-1",
                "total": 10.0,
                "currency": None,
            },
        ),
        fiscal_years=(
            {
                "id": "fy-2026",
                "code": "FY2026",
                "periodStart": "2026-01-01T00:00:00.000+00:00",
                "periodEnd": "2026-12-31T00:00:00.000+00:00",
            },
        ),
        acquisition_methods=METHODS,
    )


@pytest.mark.parametrize(
    ("order_format", "expected"),
    [
        ("Physical Resource", Medium.PRINT),
        ("Electronic Resource", Medium.ELECTRONIC),
        ("P/E Mix", Medium.PRINT_AND_ELECTRONIC),
        ("Other", Medium.OTHER),
    ],
)
def test__map__order_format__sets_medium(order_format, expected):
    resources, _ = map_resources(
        build_snapshot(order_format=order_format), MAPPING, INSTITUTION
    )

    assert resources[0].medium is expected


def test__map__unknown_order_format__falls_back_to_other():
    resources, warnings = map_resources(
        build_snapshot(order_format="Future Format"), MAPPING, INSTITUTION
    )

    assert resources[0].medium is Medium.OTHER
    assert any("unknown orderFormat" in warning for warning in warnings)


@pytest.mark.parametrize(
    ("method", "order_type", "is_package", "expected"),
    [
        ("m-purchase", "One-Time", False, CostType.ONE_OFF_PURCHASE),
        ("m-purchase", "One-Time", True, CostType.PACKAGE_PURCHASE),
        ("m-purchase", "Ongoing", False, CostType.SUBSCRIPTION),
        ("m-purchase", "Ongoing", True, CostType.PACKAGE_LICENSE),
        ("m-dda", "One-Time", False, CostType.PAY_PER_VIEW),
        ("m-unknown", "One-Time", False, CostType.OTHER),
    ],
)
def test__map__acquisition_method__sets_cost_type(
    method, order_type, is_package, expected
):
    snapshot = build_snapshot(
        method=method, order_type=order_type, is_package=is_package
    )
    warnings: list[str] = []

    assert (
        cost_type_for(
            snapshot.order_lines[0],
            snapshot.composite_orders[0],
            snapshot,
            warnings,
        )
        is expected
    )


def test__map__cost_type_tag__overrides_derivation():
    snapshot = build_snapshot(tags=("ibis:cost-type=pledge",))
    warnings: list[str] = []

    assert (
        cost_type_for(
            snapshot.order_lines[0],
            snapshot.composite_orders[0],
            snapshot,
            warnings,
        )
        is CostType.PLEDGE
    )
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/plugin/test_mapper_cost_type.py -v`

Expected: FAIL with `ImportError` for `cost_type_for`; the medium tests also fail because `map_resources` still uses the placeholder `Medium.OTHER`.

**Step 3: Implement medium and cost type**

Add to `ibis_folio/mapper/classification.py`:

```python
from ibis_opencost.vocab import CostType, Medium
from .helpers import _index
from .snapshot import FolioSnapshot

MEDIUM_BY_FORMAT = {
    "Physical Resource": Medium.PRINT,
    "Electronic Resource": Medium.ELECTRONIC,
    "P/E Mix": Medium.PRINT_AND_ELECTRONIC,
    "Other": Medium.OTHER,
}

LICENSE_COST_TYPES = {
    CostType.SINGLE_LICENSE,
    CostType.PACKAGE_LICENSE,
    CostType.SUBSCRIPTION,
    CostType.PLEDGE,
}


def _tag_value(line: dict, key: str) -> str | None:
    for tag in (line.get("tags") or {}).get("tagList", []):
        if tag.startswith(f"{key}="):
            return tag.split("=", 1)[1].strip()
    return None


def _medium(line: dict, warnings: list[str]) -> Medium:
    order_format = line.get("orderFormat")
    medium = MEDIUM_BY_FORMAT.get(order_format)
    if medium is None:
        warnings.append(f"unknown orderFormat {order_format!r}; mapped to other")
        return Medium.OTHER
    return medium


def cost_type_for(
    line: dict,
    order: dict,
    snapshot: FolioSnapshot,
    warnings: list[str],
) -> CostType:
    override = _tag_value(line, "ibis:cost-type")
    if override:
        try:
            return CostType(override)
        except ValueError:
            warnings.append(f"invalid ibis:cost-type tag {override!r}; ignored")

    methods = _index(snapshot.acquisition_methods)
    method = (methods.get(line.get("acquisitionMethod")) or {}).get("value", "")
    order_type = order.get("orderType")
    is_package = bool(line.get("isPackage"))

    if method in {"Purchase", "Purchase At Vendor System", "Approval Plan"}:
        if order_type == "One-Time":
            return (
                CostType.PACKAGE_PURCHASE if is_package else CostType.ONE_OFF_PURCHASE
            )
        if order_type == "Ongoing":
            return CostType.PACKAGE_LICENSE if is_package else CostType.SUBSCRIPTION
    if method == "Demand Driven Acquisitions (DDA)":
        return CostType.PAY_PER_VIEW
    if method in {"Evidence Based Acquisitions (EBA)"}:
        return CostType.OTHER

    warnings.append(f"unmapped acquisition method {method!r}; cost_type=other")
    return CostType.OTHER
```

Then replace the hard-coded `medium=Medium.OTHER` and add `cost_type` use in `map_resources`:

```python
        cost_type = cost_type_for(line, order, snapshot, warnings)
        resources.append(
            ResourceData(
                ...
                medium=_medium(line, warnings),
                ...
            )
        )
```

In `core.py`, import `cost_type_for` and `_medium` from
`.classification`. In `mapper/__init__.py`, add
`from .classification import cost_type_for`.

The `cost_type` is needed by periods in Task 13; store it in a local variable now. Do not add it to `ResourceData`.

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/plugin/test_mapper_cost_type.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/mapper/classification.py \
  tests/unit/plugin/test_mapper_cost_type.py
git commit -m "feat(mapper): map medium and cost type"
```

### Task 12: Map resource type and scope via configuration

**Files:**
- Modify: `ibis_folio/mapper/classification.py`
- Create: `tests/unit/plugin/test_mapper_classification.py`

**Step 1: Write the failing tests**

```python
from ibis_folio.mapper import map_resources
from ibis_folio.mapping import MappingConfig
from ibis_opencost.model import Institution
from ibis_folio.snapshot import FolioSnapshot
from ibis_opencost.vocab import ResourceType, Scope

INSTITUTION = Institution(name="Example Library")
MAPPING = MappingConfig(
    resource_type={
        "statistical_code": {"database": "database"},
        "mode_of_issuance": {"serial": "journal"},
        "instance_type": {"text": "book"},
        "material_type": {"buch": "book"},
    },
    scope={"fund_codes": {"konsort": "consortial"}},
)


def build_snapshot(
    statistical_code_ids=(),
    line_overrides=None,
    order_overrides=None,
):
    instance = {
        "id": "i-1",
        "instanceTypeId": "it-text",
        "modeOfIssuanceId": "mo-serial",
        "statisticalCodeIds": list(statistical_code_ids),
        "identifiers": [],
    }
    line = {
        "id": "line-1",
        "purchaseOrderId": "order-1",
        "poLineNumber": "10000-1",
        "titleOrPackage": "Book A",
        "orderFormat": "Physical Resource",
        "acquisitionMethod": "m-purchase",
        "isPackage": False,
        "details": {"productIds": []},
        "physical": {"materialType": "mt-book"},
        "fundDistribution": [{"code": "KONSORT"}],
        "instanceId": "i-1",
        "tags": {"tagList": []},
    }
    order = {
        "id": "order-1",
        "approved": True,
        "orderType": "One-Time",
        "approvalDate": "2026-01-10T00:00:00.000+00:00",
        "vendor": "org-1",
        "acqUnitIds": [],
    }
    line.update(line_overrides or {})
    order.update(order_overrides or {})

    return FolioSnapshot(
        order_lines=(line,),
        composite_orders=(order,),
        organizations=({"id": "org-1", "name": "De Gruyter"},),
        instances=(instance,),
        statistical_codes=(
            {"id": "sc-db", "name": "DATABASE"},
            {"id": "sc-a", "name": "A"},
            {"id": "sc-b", "name": "B"},
        ),
        modes_of_issuance=({"id": "mo-serial", "name": "serial"},),
        instance_types=({"id": "it-text", "name": "Text"},),
        material_types=({"id": "mt-book", "name": "Buch"},),
        acquisition_methods=({"id": "m-purchase", "value": "Purchase"},),
        invoices=(
            {
                "id": "invoice-1",
                "folioInvoiceNo": "10000",
                "status": "Paid",
                "vendorId": "org-1",
                "currency": "EUR",
                "invoiceDate": "2026-02-01T00:00:00.000+00:00",
                "paymentDate": "2026-02-05T00:00:00.000+00:00",
                "fiscalYearId": "fy-2026",
            },
        ),
        invoice_lines=(
            {
                "id": "invoice-line-1",
                "invoiceId": "invoice-1",
                "poLineId": "line-1",
                "total": 10.0,
                "currency": None,
            },
        ),
        fiscal_years=(
            {
                "id": "fy-2026",
                "code": "FY2026",
                "periodStart": "2026-01-01T00:00:00.000+00:00",
                "periodEnd": "2026-12-31T00:00:00.000+00:00",
            },
        ),
    )


def test__map__statistical_code__sets_resource_type():
    resources, _ = map_resources(
        build_snapshot(statistical_code_ids=("sc-db",)), MAPPING, INSTITUTION
    )

    assert resources[0].resource_type is ResourceType.DATABASE


def test__map__mode_of_issuance__wins_over_material_type():
    resources, _ = map_resources(build_snapshot(), MAPPING, INSTITUTION)

    assert resources[0].resource_type is ResourceType.JOURNAL


def test__map__conflicting_statistical_codes__fall_back_to_other():
    resources, warnings = map_resources(
        build_snapshot(statistical_code_ids=("sc-a", "sc-b")),
        MappingConfig(
            resource_type={"statistical_code": {"a": "database", "b": "journal"}},
            scope={},
        ),
        INSTITUTION,
    )

    assert resources[0].resource_type is ResourceType.OTHER
    assert any("conflicting resource_type" in warning for warning in warnings)


def test__map__resource_type_tag__overrides_configuration():
    resources, _ = map_resources(
        build_snapshot(line_overrides={"tags": {"tagList": ["ibis:resource-type=book"]}}),
        MAPPING,
        INSTITUTION,
    )

    assert resources[0].resource_type is ResourceType.BOOK


def test__map__license_with_fund_mapping__sets_scope():
    resources, _ = map_resources(
        build_snapshot(
            line_overrides={"isPackage": True},
            order_overrides={"orderType": "Ongoing"},
        ),
        MAPPING,
        INSTITUTION,
    )

    assert resources[0].scope is Scope.CONSORTIAL


def test__map__one_off_purchase__omits_scope():
    resources, _ = map_resources(build_snapshot(), MAPPING, INSTITUTION)

    assert resources[0].scope is None
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/plugin/test_mapper_classification.py -v`

Expected: FAIL because `map_resources` still returns `ResourceType.OTHER` and `scope=None`.

**Step 3: Implement classification helpers**

Add to `ibis_folio/mapper/classification.py`:

```python
from ibis_opencost.vocab import ResourceType, Scope


def _lookup_names(values, records: dict[str, dict]) -> list[str]:
    names: list[str] = []
    for value in values:
        record = records.get(value)
        if record and record.get("name"):
            names.append(record["name"])
    return names


def _resource_type(
    line: dict,
    instance: dict,
    snapshot: FolioSnapshot,
    mapping,
    warnings: list[str],
) -> ResourceType:
    override = _tag_value(line, "ibis:resource-type")
    if override:
        try:
            return ResourceType(override)
        except ValueError:
            warnings.append(f"invalid ibis:resource-type tag {override!r}; ignored")

    statistical_codes = _index(snapshot.statistical_codes)
    modes = _index(snapshot.modes_of_issuance)
    instance_types = _index(snapshot.instance_types)
    material_types = _index(snapshot.material_types)

    levels = (
        (
            "statistical_code",
            _lookup_names(instance.get("statisticalCodeIds", []), statistical_codes),
        ),
        (
            "mode_of_issuance",
            _lookup_names([instance.get("modeOfIssuanceId")], modes),
        ),
        (
            "instance_type",
            _lookup_names([instance.get("instanceTypeId")], instance_types),
        ),
        (
            "material_type",
            _lookup_names(
                [(line.get("physical") or {}).get("materialType")], material_types
            ),
        ),
    )

    for level, values in levels:
        targets = {
            target
            for value in values
            if (target := mapping.lookup("resource_type", level, value))
        }
        if len(targets) == 1:
            return ResourceType(next(iter(targets)))
        if len(targets) > 1:
            warnings.append(
                f"conflicting resource_type at {level}: {sorted(targets)}; mapped to other"
            )
            return ResourceType.OTHER

    return ResourceType.OTHER


def _scope(
    line: dict,
    order: dict,
    snapshot: FolioSnapshot,
    mapping,
    cost_type: CostType,
    warnings: list[str],
) -> Scope | None:
    if cost_type not in LICENSE_COST_TYPES:
        return None

    acquisition_units = _index(snapshot.acquisition_units)
    targets: set[str] = set()
    for distribution in line.get("fundDistribution", []):
        target = mapping.lookup("scope", "fund_codes", distribution.get("code", ""))
        if target:
            targets.add(target)
    for unit_id in order.get("acqUnitIds", []):
        name = (acquisition_units.get(unit_id) or {}).get("name")
        if name:
            target = mapping.lookup("scope", "acquisition_units", name)
            if target:
                targets.add(target)

    if len(targets) == 1:
        return Scope(next(iter(targets)))
    if len(targets) > 1:
        warnings.append(f"conflicting scope values {sorted(targets)}; omitted")
    return None
```

Update `map_resources` to compute and pass these values:

```python
        cost_type = cost_type_for(line, order, snapshot, warnings)
        resources.append(
            ResourceData(
                name=_name(line, instance),
                identifiers=_identifiers(line, instance),
                resource_type=_resource_type(
                    line, instance, snapshot, mapping, warnings
                ),
                medium=_medium(line, warnings),
                scope=_scope(line, order, snapshot, mapping, cost_type, warnings),
                vendor=_vendor(order, organizations),
                institution=institution,
                cost_periods=(),
                amounts_reserved=(),
            )
        )
```

In `core.py`, import `_resource_type` and `_scope` from
`.classification` and use them in the `ResourceData` constructor shown above.

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/plugin/test_mapper_classification.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/mapper/classification.py \
  tests/unit/plugin/test_mapper_classification.py
git commit -m "feat(mapper): map resource type and scope from configuration"
```

---

### Task 13: Map periods, invoices, and cost items

**Files:**
- Create: `ibis_folio/mapper/periods.py`
- Create: `tests/unit/plugin/test_mapper_periods.py`

**Step 1: Write the failing tests**

```python
from decimal import Decimal

from ibis_folio.mapper import map_resources
from ibis_folio.mapping import MappingConfig
from ibis_opencost.model import Institution
from ibis_folio.snapshot import FolioSnapshot
from ibis_opencost.vocab import CostType

INSTITUTION = Institution(name="Example Library")
MAPPING = MappingConfig(resource_type={}, scope={})


def build_snapshot(invoice_overrides=None, with_invoice=True, fiscal_years=None):
    invoice = {
        "id": "invoice-1",
        "folioInvoiceNo": "10000",
        "status": "Paid",
        "vendorId": "org-1",
        "currency": "EUR",
        "invoiceDate": "2026-02-01T00:00:00.000+00:00",
        "paymentDate": "2026-02-05T00:00:00.000+00:00",
        "fiscalYearId": "fy-2026",
    }
    invoice.update(invoice_overrides or {})
    return FolioSnapshot(
        order_lines=(
            {
                "id": "line-1",
                "purchaseOrderId": "order-1",
                "poLineNumber": "10000-1",
                "titleOrPackage": "Book A",
                "orderFormat": "Physical Resource",
                "acquisitionMethod": "m-purchase",
                "isPackage": False,
                "details": {"productIds": []},
                "metadata": {"createdDate": "2026-01-05T00:00:00.000+00:00"},
                "tags": {"tagList": []},
            },
        ),
        composite_orders=(
            {
                "id": "order-1",
                "approved": True,
                "orderType": "One-Time",
                "approvalDate": "2026-01-10T00:00:00.000+00:00",
                "vendor": "org-1",
            },
        ),
        organizations=({"id": "org-1", "name": "De Gruyter"},),
        acquisition_methods=({"id": "m-purchase", "value": "Purchase"},),
        invoices=(invoice,) if with_invoice else (),
        invoice_lines=(
            (
                {
                    "id": "invoice-line-1",
                    "invoiceId": "invoice-1",
                    "poLineId": "line-1",
                    "total": 120.0,
                    "currency": None,
                },
            )
            if with_invoice
            else ()
        ),
        fiscal_years=(
            fiscal_years
            if fiscal_years is not None
            else (
                {
                    "id": "fy-2026",
                    "code": "FY2026",
                    "periodStart": "2026-01-01T00:00:00.000+00:00",
                    "periodEnd": "2026-12-31T23:59:59.000+00:00",
                },
            )
        ),
    )


def test__map__paid_invoice__uses_fiscal_year():
    resources, _ = map_resources(build_snapshot(), MAPPING, INSTITUTION)

    period = resources[0].cost_periods[0]
    assert period.group_id == "FY2026"
    assert period.period_from == "2026-01-01"
    assert period.period_to == "2026-12-31"


def test__map__paid_invoice__uses_invoice_share():
    resources, _ = map_resources(build_snapshot(), MAPPING, INSTITUTION)

    invoice = resources[0].cost_periods[0].invoices[0]
    assert invoice.number == "10000"
    assert invoice.creditor == "De Gruyter"
    assert invoice.currency == "EUR"
    assert invoice.invoice_date == "2026-02-01"
    assert invoice.paid_date == "2026-02-05"
    assert invoice.amount_invoice == Decimal("120.0")
    assert invoice.amounts_paid[0].amount == Decimal("120.0")
    assert invoice.amounts_paid[0].cost_type is CostType.ONE_OFF_PURCHASE


def test__map__no_invoice__creates_degenerate_period():
    resources, _ = map_resources(
        build_snapshot(with_invoice=False), MAPPING, INSTITUTION
    )

    period = resources[0].cost_periods[0]
    assert period.group_id == "10000-1"
    assert period.period_from == "2026-01-10"
    assert period.period_to == "2026-01-10"
    assert period.invoices == ()


def test__map__missing_fiscal_year__uses_invoice_date():
    resources, _ = map_resources(
        build_snapshot(
            invoice_overrides={"fiscalYearId": None},
            fiscal_years=(),
        ),
        MAPPING,
        INSTITUTION,
    )

    period = resources[0].cost_periods[0]
    assert period.group_id == "10000"
    assert period.period_from == "2026-02-01"
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/plugin/test_mapper_periods.py -v`

Expected: FAIL because `map_resources` still emits empty `cost_periods`.

**Step 3: Implement period and invoice mapping**

Add to `ibis_folio/mapper/periods.py`:

```python
from decimal import Decimal

from ibis_opencost.model import AmountPaid, CostPeriodData, InvoiceData
from ibis_opencost.vocab import CostType
from .helpers import _index
from .snapshot import FolioSnapshot


def _date(value: str | None, fallback: str) -> str:
    return value[:10] if value else fallback


def _periods(
    line: dict,
    order: dict,
    paid_lines: list[dict],
    snapshot: FolioSnapshot,
    cost_type: CostType,
    sync_date: str,
    warnings: list[str],
) -> tuple[CostPeriodData, ...]:
    invoices = _index(snapshot.invoices)
    organizations = _index(snapshot.organizations)
    fiscal_years = _index(snapshot.fiscal_years)

    if not paid_lines:
        date = _date(
            order.get("approvalDate"),
            _date(
                (line.get("metadata") or {}).get("createdDate"),
                sync_date,
            ),
        )
        return (
            CostPeriodData(
                group_id=line.get("poLineNumber") or line["id"],
                period_from=date,
                period_to=date,
            ),
        )

    grouped: dict[str, dict] = {}
    for invoice_line in paid_lines:
        invoice = invoices[invoice_line["invoiceId"]]
        fiscal_year = fiscal_years.get(invoice.get("fiscalYearId"))
        key = invoice.get("fiscalYearId") or invoice["id"]
        group = grouped.setdefault(
            key,
            {"fiscal_year": fiscal_year, "invoices": {}},
        )
        group["invoices"].setdefault(
            invoice["id"], {"invoice": invoice, "lines": []}
        )["lines"].append(invoice_line)

    periods: list[CostPeriodData] = []
    for group in grouped.values():
        fiscal_year = group["fiscal_year"]
        first_invoice = next(iter(group["invoices"].values()))["invoice"]
        if fiscal_year:
            group_id = fiscal_year["code"]
            period_from = _date(fiscal_year.get("periodStart"), sync_date)
            period_to = _date(fiscal_year.get("periodEnd"), sync_date)
        else:
            group_id = first_invoice.get("folioInvoiceNo") or first_invoice["id"]
            period_from = period_to = _date(first_invoice.get("invoiceDate"), sync_date)

        invoice_data: list[InvoiceData] = []
        for entry in group["invoices"].values():
            invoice = entry["invoice"]
            currency = (
                entry["lines"][0].get("currency") or invoice.get("currency") or "EUR"
            )
            amounts_paid = tuple(
                AmountPaid(
                    currency=currency,
                    amount=Decimal(str(invoice_line["total"])),
                    cost_type=cost_type,
                    vat=None,
                )
                for invoice_line in entry["lines"]
            )
            organization = organizations.get(invoice.get("vendorId"), {})
            invoice_data.append(
                InvoiceData(
                    number=invoice.get("folioInvoiceNo"),
                    creditor=organization.get("name"),
                    currency=currency,
                    invoice_date=_date(invoice.get("invoiceDate"), sync_date),
                    paid_date=(
                        _date(invoice.get("paymentDate"), sync_date)
                        if invoice.get("paymentDate")
                        else None
                    ),
                    amount_invoice=sum(
                        (amount.amount for amount in amounts_paid), Decimal("0")
                    ),
                    amounts_paid=amounts_paid,
                )
            )
        periods.append(
            CostPeriodData(
                group_id=group_id,
                period_from=period_from,
                period_to=period_to,
                invoices=tuple(invoice_data),
            )
        )
    return tuple(periods)
```

Then in `map_resources` add a `sync_date` parameter and use `_periods`:

```python
def map_resources(
    snapshot: FolioSnapshot,
    mapping,
    institution: Institution,
    sync_date: str | None = None,
) -> tuple[list[ResourceData], list[str]]:
    ...
    sync_date = sync_date or date.today().isoformat()
    ...
                cost_periods=_periods(
                    line, order, paid, snapshot, cost_type, sync_date, warnings
                ),
```

Add `from datetime import date` at the top. In `core.py`, import
`_periods` from `.periods` and pass `paid`, `cost_type`, `sync_date`, and
`warnings` as shown.

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/plugin/test_mapper_periods.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/mapper/periods.py tests/unit/plugin/test_mapper_periods.py
git commit -m "feat(mapper): map fiscal-year periods, invoices and cost items"
```

---

### Task 14: Map reservations

**Files:**
- Create: `ibis_folio/mapper/reservations.py`
- Create: `tests/unit/plugin/test_mapper_reservations.py`

**Step 1: Write the failing tests**

```python
import json
from decimal import Decimal
from pathlib import Path

from ibis_folio.mapper import map_resources
from ibis_folio.mapping import MappingConfig
from ibis_opencost.model import Institution
from ibis_folio.snapshot import FolioSnapshot

INSTITUTION = Institution(name="Example Library")
MAPPING = MappingConfig(resource_type={}, scope={})


def transaction(amount, status="Unreleased", fy="fy-2026"):
    return {
        "amount": amount,
        "currency": "USD",
        "fiscalYearId": fy,
        "encumbrance": {"status": status, "sourcePoLineId": "line-1"},
    }


def build_snapshot(transactions):
    return FolioSnapshot(
        order_lines=(
            {
                "id": "line-1",
                "purchaseOrderId": "order-1",
                "poLineNumber": "10000-1",
                "titleOrPackage": "Book A",
                "orderFormat": "Physical Resource",
                "acquisitionMethod": "m-purchase",
                "isPackage": False,
                "details": {"productIds": []},
                "tags": {"tagList": []},
            },
        ),
        composite_orders=(
            {
                "id": "order-1",
                "approved": True,
                "orderType": "One-Time",
                "approvalDate": "2026-01-10T00:00:00.000+00:00",
            },
        ),
        acquisition_methods=({"id": "m-purchase", "value": "Purchase"},),
        encumbrances=tuple(transactions),
        fiscal_years=({"id": "fy-2026", "code": "FY2026"},),
    )


def test__map__unreleased_encumbrances__aggregate_by_key():
    resources, _ = map_resources(
        build_snapshot([transaction(50), transaction(50)]), MAPPING, INSTITUTION
    )

    reserved = resources[0].amounts_reserved
    assert len(reserved) == 1
    assert reserved[0].amount == Decimal("100.0")
    assert reserved[0].fiscal_year == "FY2026"
    assert reserved[0].currency == "USD"


def test__map__released_encumbrance__is_skipped():
    resources, _ = map_resources(
        build_snapshot([transaction(50, status="Released")]), MAPPING, INSTITUTION
    )

    assert resources[0].amounts_reserved == ()


def test__map__missing_encumbrance_status__warns_and_skips():
    missing_status = transaction(50)
    missing_status["encumbrance"].pop("status")

    resources, warnings = map_resources(
        build_snapshot([missing_status]), MAPPING, INSTITUTION
    )

    assert resources[0].amounts_reserved == ()
    assert any("missing encumbrance status" in warning for warning in warnings)


def test__map__captured_fixture_dataset__has_expected_costs():
    fixtures = Path(__file__).parents[3] / "tests" / "fixtures" / "folio"

    def load(name: str, key: str):
        return tuple(json.loads((fixtures / f"{name}.json").read_text())[key])

    snapshot_data = FolioSnapshot(
        order_lines=load("order_lines", "poLines"),
        composite_orders=load("composite_orders", "purchaseOrders"),
        organizations=load("organizations", "organizations"),
        invoices=load("invoices", "invoices"),
        invoice_lines=load("invoice_lines", "invoiceLines"),
        encumbrances=load("encumbrances", "transactions"),
        instances=load("instances", "instances"),
        acquisition_methods=load("acquisition_methods", "acquisitionMethods"),
        material_types=load("material_types", "mtypes"),
        instance_types=load("instance_types", "instanceTypes"),
        modes_of_issuance=load("modes_of_issuance", "issuanceModes"),
        statistical_codes=load("statistical_codes", "statisticalCodes"),
        acquisition_units=load("acquisition_units", "acquisitionsUnits"),
        fiscal_years=load("fiscal_years", "fiscalYears"),
    )

    resources, _ = map_resources(
        snapshot_data,
        MappingConfig(resource_type={}, scope={}),
        INSTITUTION,
        sync_date="2026-11-23",
    )

    paid = sum(
        (
            amount.amount
            for resource in resources
            for period in resource.cost_periods
            for invoice in period.invoices
            for amount in invoice.amounts_paid
        ),
        Decimal("0"),
    )
    reserved = sum(
        (
            amount.amount
            for resource in resources
            for amount in resource.amounts_reserved
        ),
        Decimal("0"),
    )

    assert len(resources) == 9
    assert paid == Decimal("120.0")
    assert reserved == Decimal("200.0")
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/plugin/test_mapper_reservations.py -v`

Expected: FAIL because `map_resources` still emits empty `amounts_reserved`.

**Step 3: Implement reservation mapping**

Add to `ibis_folio/mapper/reservations.py`:

```python
from decimal import Decimal

from ibis_opencost.model import AmountReserved
from ibis_opencost.vocab import CostType
from .helpers import _index
from .snapshot import FolioSnapshot


def _reservations(
    encumbrances: list[dict],
    snapshot: FolioSnapshot,
    cost_type: CostType,
    warnings: list[str],
) -> tuple[AmountReserved, ...]:
    fiscal_years = _index(snapshot.fiscal_years)
    aggregated: dict[tuple[str, CostType, str | None], Decimal] = {}

    for transaction in encumbrances:
        encumbrance = transaction.get("encumbrance") or {}
        status = encumbrance.get("status")
        if status is None:
            warnings.append(
                f"missing encumbrance status for {transaction.get('id')}; skipped"
            )
            continue
        if status != "Unreleased":
            continue
        amount = transaction.get("amount")
        currency = transaction.get("currency")
        if amount is None or not currency:
            warnings.append(
                f"incomplete encumbrance {transaction.get('id')}; skipped"
            )
            continue
        fiscal_year = (fiscal_years.get(transaction.get("fiscalYearId")) or {}).get(
            "code"
        )
        key = (currency, cost_type, fiscal_year)
        aggregated[key] = aggregated.get(key, Decimal("0")) + Decimal(str(amount))

    return tuple(
        AmountReserved(
            currency=currency,
            amount=amount,
            cost_type=key_cost_type,
            fiscal_year=fiscal_year,
        )
        for (currency, key_cost_type, fiscal_year), amount in aggregated.items()
    )
```

Then in `map_resources` pass reservations:

```python
                amounts_reserved=_reservations(
                    reserved, snapshot, cost_type, warnings
                ),
```

In `core.py`, import `_reservations` from `.reservations`.

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/plugin/test_mapper_reservations.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/mapper/reservations.py \
  tests/unit/plugin/test_mapper_reservations.py
git commit -m "feat(mapper): map unreleased encumbrances as reservations"
```

---

### Task 15: Add the plugin pipeline entry point

**Files:**
- Create: `ibis_folio/pipeline.py`
- Create: `tests/unit/plugin/test_pipeline.py`

**Step 1: Write the failing test**

```python
from pathlib import Path

import xmlschema

from ibis_folio import pipeline
from ibis_folio.config import FolioConfig
from ibis_folio.mapping import MappingConfig
from ibis_opencost.model import Institution
from ibis_folio.snapshot import FolioSnapshot

ROOT = Path(__file__).parents[3]
XSD = ROOT / "docs" / "xsd" / "opencost_ibis.xsd"


def test__build_resource_xml__collects_maps_and_validates(monkeypatch):
    snapshot = FolioSnapshot(
        order_lines=(
            {
                "id": "line-1",
                "purchaseOrderId": "order-1",
                "poLineNumber": "10000-1",
                "titleOrPackage": "Book A",
                "orderFormat": "Physical Resource",
                "acquisitionMethod": "m-purchase",
                "isPackage": False,
                "details": {"productIds": []},
                "tags": {"tagList": []},
            },
        ),
        composite_orders=(
            {
                "id": "order-1",
                "approved": True,
                "orderType": "One-Time",
                "approvalDate": "2026-01-10T00:00:00.000+00:00",
            },
        ),
        acquisition_methods=({"id": "m-purchase", "value": "Purchase"},),
    )
    monkeypatch.setattr(pipeline, "collect", lambda client: snapshot)

    raw, warnings = pipeline.build_resource_xml(
        FolioConfig(
            base_url="http://folio.test",
            tenant="diku",
            username="u",
            password="p",
        ),
        MappingConfig(resource_type={}, scope={}),
        Institution(name="Example Library"),
        XSD,
        client=object(),
        sync_date="2026-11-23",
    )

    assert warnings == []
    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/plugin/test_pipeline.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement the pipeline**

```python
from __future__ import annotations

from pathlib import Path

from .client import FolioClient
from .config import FolioConfig
from .mapping import MappingConfig
from .mapper import map_resources
from ibis_opencost.model import Institution
from .snapshot import collect
from .writer import write_xml


def build_resource_xml(
    config: FolioConfig,
    mapping: MappingConfig,
    institution: Institution,
    schema_path: Path,
    client=None,
    sync_date: str | None = None,
) -> tuple[bytes, list[str]]:
    owns_client = client is None
    active_client = client or FolioClient(config)
    try:
        snapshot = collect(active_client)
        resources, warnings = map_resources(
            snapshot, mapping, institution, sync_date=sync_date
        )
        raw = write_xml(resources, schema_path)
        return raw, warnings
    finally:
        if owns_client:
            active_client.close()
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/plugin/test_pipeline.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add ibis_folio/pipeline.py tests/unit/plugin/test_pipeline.py
git commit -m "feat(plugin): add XML pipeline entry point"
```

---

### Task 15a: Add the standalone `export` CLI

**Files:**
- Create: `ibis_folio/cli.py`
- Create: `ibis_folio/__main__.py`
- Create: `tests/unit/plugin/test_cli.py`

**Step 1: Write the failing test**

```python
from pathlib import Path

from ibis_folio import cli


def test__cli__writes_xml_and_prints_warnings(monkeypatch, tmp_path: Path):
    output = tmp_path / "module-1.xml"
    monkeypatch.setenv("FOLIO_BASE_URL", "http://folio.test")
    monkeypatch.setenv("FOLIO_TENANT", "diku")
    monkeypatch.setenv("FOLIO_USERNAME", "u")
    monkeypatch.setenv("FOLIO_PASSWORD", "p")
    monkeypatch.setenv("IBIS_INSTITUTION_NAME", "Example Library")
    monkeypatch.setenv("IBIS_MAPPING_FILE", "config/ibis-mapping.yaml")
    monkeypatch.setattr(
        cli,
        "build_resource_xml",
        lambda *args, **kwargs: (b"<data/>", ["one warning"]),
    )

    cli.main(["--out", str(output)])

    assert output.read_bytes() == b"<data/>"
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/plugin/test_cli.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement the CLI**

`ibis_folio/cli.py`:

```python
from __future__ import annotations

import argparse
import os
from pathlib import Path

from .config import FolioConfig
from .mapping import MappingConfig
from ibis_opencost.model import Institution
from .pipeline import build_resource_xml
from ibis_opencost.vocab import InstitutionNameType


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m ibis_folio export")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    config = FolioConfig(
        base_url=os.environ["FOLIO_BASE_URL"],
        tenant=os.environ["FOLIO_TENANT"],
        username=os.environ["FOLIO_USERNAME"],
        password=os.environ["FOLIO_PASSWORD"],
    )
    mapping = MappingConfig.load(
        Path(os.environ.get("IBIS_MAPPING_FILE", "config/ibis-mapping.yaml"))
    )
    institution = Institution(
        name=os.environ["IBIS_INSTITUTION_NAME"],
        name_type=InstitutionNameType(
            os.environ.get("IBIS_INSTITUTION_NAME_TYPE", "full")
        ),
    )
    raw_xml, warnings = build_resource_xml(
        config,
        mapping,
        institution,
        Path("docs/xsd/opencost_ibis.xsd"),
    )
    args.out.write_bytes(raw_xml)
    print(f"wrote {args.out}")
    for warning in warnings:
        print(f"  warning: {warning}")
```

`ibis_folio/__main__.py`:

```python
from .cli import main

main()
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/plugin/test_cli.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

---

## Phase B — Portal ingestion

### Task 16: Create the `config.data` app and models

**Files:**
- Create: `config/data/__init__.py`
- Create: `config/data/apps.py`
- Create: `config/data/models/__init__.py`
- Create: `config/data/models/constants.py`
- Create: `config/data/models/source.py`
- Create: `config/data/models/import_record.py`
- Create: `config/data/models/resource.py`
- Create: `config/data/models/resource_identifier.py`
- Create: `config/data/models/invoice.py`
- Create: `config/data/models/cost_period.py`
- Create: `config/data/models/cost_item.py`
- Create: `config/data/models/reservation.py`
- Create: `config/data/migrations/__init__.py`
- Modify: `config/settings.py`
- Create: `tests/unit/portal/test_models.py`

**Step 1: Write the failing test**

```python
import pytest
from django.db import IntegrityError

from config.data.models import Import, Source

pytestmark = pytest.mark.django_db


def test__source__active_import_is_unique():
    source = Source.objects.create(kind=Source.Kind.FOLIO, name="folio-diku")
    Import.objects.create(source=source, raw_xml="<data/>", content_hash="a")

    with pytest.raises(IntegrityError):
        Import.objects.create(source=source, raw_xml="<data/>", content_hash="b")
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/portal/test_models.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'config.data'`.

**Step 3: Implement app and models**

`config/data/apps.py`:

```python
from django.apps import AppConfig


class DataConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "config.data"
    label = "data"
```

`config/data/models/` — one class per file:

| File | Class |
|---|---|
| `constants.py` | `_choices`, `CURRENCY_CHECK`, `DATE_CHECK` |
| `source.py` | `Source` |
| `import_record.py` | `Import` |
| `resource.py` | `Resource` |
| `resource_identifier.py` | `ResourceIdentifier` |
| `invoice.py` | `Invoice` |
| `cost_period.py` | `CostPeriod` |
| `cost_item.py` | `CostItem` |
| `reservation.py` | `Reservation` |

The reference implementation below is split across those files. Each model
module imports `django.db.models`, the needed vocabulary/constants, and the
related model class explicitly. `constants.py` owns the shared helpers:

```python
from django.db.models import Q

from ibis_opencost.vocab import (
    CostType,
    IdentifierType,
    InstitutionIdType,
    InstitutionNameType,
    Medium,
    ResourceType,
    Scope,
)


def _choices(enum) -> list[tuple[str, str]]:
    return [(item.value, item.value) for item in enum]


CURRENCY_CHECK = Q(currency__regex=r"^[A-Z]{3}$")
DATE_CHECK = Q(invoice_date__regex=r"^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$")
```

The model classes (distribute one per file):

```python
# Each model file imports only what it needs, e.g.:
# from django.db import models
# from django.db.models import F, Q
# from ibis_opencost.vocab import (
#     CostType, IdentifierType, InstitutionIdType, InstitutionNameType,
#     Medium, ResourceType, Scope,
# )
# from .constants import _choices, CURRENCY_CHECK, DATE_CHECK
# from .resource import Resource
# from .import_record import Import

# config/data/models/source.py
class Source(models.Model):
    class Kind(models.TextChoices):
        FOLIO = "folio", "FOLIO"
        OPEN_COST_FILE = "open-cost-file", "openCost file"

    kind = models.CharField(max_length=32, choices=Kind.choices)
    name = models.CharField(max_length=255)
    tenant = models.CharField(max_length=64, blank=True, default="")
    institution_name = models.CharField(max_length=512)
    institution_name_type = models.CharField(
        max_length=16,
        choices=_choices(InstitutionNameType),
        default=InstitutionNameType.FULL.value,
    )
    institution_id_value = models.CharField(max_length=255, blank=True, default="")
    institution_id_type = models.CharField(
        max_length=16,
        choices=_choices(InstitutionIdType),
        blank=True,
        default="",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "name"], name="unique_source_kind_name"
            )
        ]

    def __str__(self) -> str:
        return f"{self.kind}:{self.name}"


# config/data/models/import_record.py
class Import(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REPLACED = "replaced", "Replaced"

    source = models.ForeignKey(Source, on_delete=models.CASCADE, related_name="imports")
    raw_xml = models.TextField()
    content_hash = models.CharField(max_length=64)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source"],
                condition=Q(status="active"),
                name="one_active_import_per_source",
            )
        ]


# config/data/models/resource.py
class Resource(models.Model):
    import_record = models.ForeignKey(
        Import, on_delete=models.CASCADE, related_name="resources"
    )
    resource_name = models.CharField(max_length=512)
    resource_type = models.CharField(max_length=32, choices=_choices(ResourceType))
    medium = models.CharField(max_length=32, choices=_choices(Medium))
    scope = models.CharField(
        max_length=16, choices=_choices(Scope), blank=True, default=""
    )
    vendor = models.CharField(max_length=512, blank=True, default="")

    class Meta:
        indexes = [
            models.Index(
                fields=["resource_type", "medium", "scope"],
                name="resource_reporting_idx",
            )
        ]

    def __str__(self) -> str:
        return self.resource_name


# config/data/models/resource_identifier.py
class ResourceIdentifier(models.Model):
    resource = models.ForeignKey(
        Resource, on_delete=models.CASCADE, related_name="identifiers"
    )
    value = models.CharField(max_length=255)
    type = models.CharField(max_length=16, choices=_choices(IdentifierType))

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["resource", "value", "type"],
                name="unique_identifier_per_resource",
            )
        ]


# config/data/models/invoice.py
class Invoice(models.Model):
    import_record = models.ForeignKey(
        Import, on_delete=models.CASCADE, related_name="invoices"
    )
    invoice_number = models.CharField(max_length=255, blank=True, default="")
    creditor = models.CharField(max_length=512, blank=True, default="")
    currency = models.CharField(max_length=3)
    invoice_date = models.CharField(max_length=10)
    paid_date = models.CharField(max_length=10, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["import_record", "creditor", "invoice_number"],
                condition=~Q(invoice_number=""),
                name="unique_invoice_per_import",
            ),
            models.CheckConstraint(condition=CURRENCY_CHECK, name="invoice_currency"),
            models.CheckConstraint(condition=DATE_CHECK, name="invoice_date_format"),
        ]
        indexes = [models.Index(fields=["invoice_date"], name="invoice_date_idx")]


# config/data/models/cost_period.py
class CostPeriod(models.Model):
    resource = models.ForeignKey(
        Resource, on_delete=models.CASCADE, related_name="cost_periods"
    )
    group_id = models.CharField(max_length=255)
    period_from = models.CharField(max_length=10)
    period_to = models.CharField(max_length=10)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["resource", "group_id"], name="unique_group_per_resource"
            ),
            models.CheckConstraint(
                condition=Q(period_from__lte=F("period_to")),
                name="period_from_before_to",
            ),
            models.CheckConstraint(
                condition=Q(period_from__regex=r"^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"),
                name="period_from_format",
            ),
            models.CheckConstraint(
                condition=Q(period_to__regex=r"^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"),
                name="period_to_format",
            ),
        ]


# config/data/models/cost_item.py
class CostItem(models.Model):
    period = models.ForeignKey(
        CostPeriod, on_delete=models.CASCADE, related_name="cost_items"
    )
    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="cost_items"
    )
    currency = models.CharField(max_length=3)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    cost_type = models.CharField(max_length=64, choices=_choices(CostType))
    vat = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=CURRENCY_CHECK, name="cost_currency")
        ]
        indexes = [
            models.Index(fields=["cost_type"], name="cost_type_idx"),
            models.Index(fields=["currency"], name="cost_currency_idx"),
        ]


# config/data/models/reservation.py
class Reservation(models.Model):
    import_record = models.ForeignKey(
        Import, on_delete=models.CASCADE, related_name="reservations"
    )
    resource = models.ForeignKey(
        Resource, on_delete=models.CASCADE, related_name="reservations"
    )
    currency = models.CharField(max_length=3)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    cost_type = models.CharField(max_length=64, choices=_choices(CostType))
    fiscal_year_code = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=CURRENCY_CHECK, name="reservation_currency")
        ]
        indexes = [
            models.Index(
                fields=["resource", "currency", "fiscal_year_code"],
                name="reservation_reporting_idx",
            )
        ]
```

`config/data/models/__init__.py` re-exports every model so Django registers
them when it imports the package:

```python
from .cost_item import CostItem
from .cost_period import CostPeriod
from .import_record import Import
from .invoice import Invoice
from .reservation import Reservation
from .resource import Resource
from .resource_identifier import ResourceIdentifier
from .source import Source

__all__ = [
    "CostItem",
    "CostPeriod",
    "Import",
    "Invoice",
    "Reservation",
    "Resource",
    "ResourceIdentifier",
    "Source",
]
```

Add to `config/settings.py`:

```python
    "config.data",
```

Generate and apply migration:

```bash
uv run python manage.py makemigrations data
uv run python manage.py migrate
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/portal/test_models.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add config/data config/settings.py tests/unit/portal/test_models.py
git commit -m "feat(data): add source-scoped module 1 domain models"
```

---

### Task 17: Import validated XML with source-scoped replacement

**Files:**
- Create: `config/actions/__init__.py`
- Create: `config/actions/import_validation.py`
- Create: `config/actions/resource_import.py`
- Create: `tests/unit/portal/test_importer_snapshot.py`

**Step 1: Write the failing tests**

```python
from pathlib import Path

import pytest

from config.actions.resource_import import ImportStatus, import_resource_xml
from config.data.models import Import, Resource, Source

pytestmark = pytest.mark.django_db
ROOT = Path(__file__).parents[3]
EXAMPLE = (ROOT / "docs" / "examples" / "resource-example.xml").read_bytes()


def source(name="folio-diku", institution="Universitätsbibliothek der TU Braunschweig"):
    return Source.objects.create(
        kind=Source.Kind.FOLIO, name=name, institution_name=institution
    )


def test__import__invalid_xml__stores_nothing():
    result = import_resource_xml(b"<wrong/>", source())

    assert result.status is ImportStatus.INVALID
    assert Import.objects.count() == 0


def test__import__same_hash__returns_unchanged():
    folio_source = source()
    first = import_resource_xml(EXAMPLE, folio_source)
    second = import_resource_xml(EXAMPLE, folio_source)

    assert first.status is ImportStatus.IMPORTED
    assert second.status is ImportStatus.UNCHANGED
    assert Import.objects.count() == 1


def test__import__replaces_only_same_source():
    folio_source = source()
    other_source = Source.objects.create(
        kind=Source.Kind.OPEN_COST_FILE,
        name="coda",
        institution_name="Universitätsbibliothek der TU Braunschweig",
    )
    import_resource_xml(EXAMPLE, folio_source)
    other_import = import_resource_xml(EXAMPLE, other_source)

    import_resource_xml(
        EXAMPLE.replace(b"<resource_name>", b"<resource_name>X", 1), folio_source
    )

    folio_imports = Import.objects.filter(source=folio_source).order_by("id")
    assert [item.status for item in folio_imports] == ["replaced", "active"]
    assert Import.objects.get(pk=other_import.import_id).status == "active"
    assert Resource.objects.filter(import_record__source=folio_source).count() == 1
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/portal/test_importer_snapshot.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement validation and replacement**

`config/actions/import_validation.py`:

```python
from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET

import xmlschema
from django.conf import settings

NS = "{https://opencost.de}"


def schema_path() -> Path:
    return Path(settings.BASE_DIR) / "docs" / "xsd" / "opencost_ibis.xsd"


def validate(raw_xml: bytes) -> list[str]:
    schema = xmlschema.XMLSchema(str(schema_path()))
    return [
        str(error.reason)
        for error in schema.iter_errors(raw_xml.decode("utf-8"))
    ]


def institution_names(root: ET.Element) -> set[str]:
    names: set[str] = set()
    for resource in root.findall(f"{NS}resource"):
        value = resource.find(f"{NS}institution/{NS}name/{NS}value")
        if value is not None and value.text:
            names.add(value.text.strip().casefold())
    return names
```

`config/actions/resource_import.py`:

```python
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import StrEnum
from xml.etree import ElementTree as ET

from django.db import transaction

from config.actions.import_validation import institution_names, validate
from config.data.models import Import, Source

NS = "{https://opencost.de}"


class ImportStatus(StrEnum):
    IMPORTED = "imported"
    UNCHANGED = "unchanged"
    INVALID = "invalid"


@dataclass
class ImportResult:
    status: ImportStatus
    import_id: int | None = None
    errors: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)


def import_resource_xml(raw_xml: bytes, source: Source) -> ImportResult:
    errors = validate(raw_xml)
    if errors:
        return ImportResult(status=ImportStatus.INVALID, errors=errors[:10])

    root = ET.fromstring(raw_xml)
    names = institution_names(root)
    if names != {source.institution_name.strip().casefold()}:
        return ImportResult(
            status=ImportStatus.INVALID,
            errors=[
                f"institution mismatch: document={sorted(names)} source={source.institution_name}"
            ],
        )

    content_hash = hashlib.sha256(raw_xml).hexdigest()
    existing = Import.objects.filter(
        source=source, status=Import.Status.ACTIVE, content_hash=content_hash
    ).first()
    if existing is not None:
        return ImportResult(status=ImportStatus.UNCHANGED, import_id=existing.pk)

    with transaction.atomic():
        previous = Import.objects.filter(
            source=source, status=Import.Status.ACTIVE
        ).first()
        if previous is not None:
            previous.resources.all().delete()
            previous.invoices.all().delete()
            previous.reservations.all().delete()
            previous.status = Import.Status.REPLACED
            previous.save(update_fields=["status"])

        record = Import.objects.create(
            source=source,
            raw_xml=raw_xml.decode("utf-8"),
            content_hash=content_hash,
            status=Import.Status.ACTIVE,
        )
        from config.actions.import_normalizer import normalize

        counts = normalize(record, root)

    return ImportResult(
        status=ImportStatus.IMPORTED, import_id=record.pk, counts=counts
    )
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/portal/test_importer_snapshot.py -v`

Expected: FAIL at the last test because `normalize` is not implemented yet. Task 17 is only complete when Task 18 lands; run this command after Task 18. For now, run only the first two tests:

Run:

```bash
uv run pytest \
  tests/unit/portal/test_importer_snapshot.py::test__import__invalid_xml__stores_nothing -v
```

Expected: PASS.

Tasks 17 and 18 form **one red-green slice**: valid-import tests and `normalize`
belong to Task 18; do not run them before `normalize` exists.

**Step 5: Stop — do not commit**

```bash
git add config/actions/__init__.py config/actions/import_validation.py \
  config/actions/resource_import.py tests/unit/portal/test_importer_snapshot.py
git commit -m "feat(actions): validate XML and replace per source"
```

---

### Task 18: Normalize XML into the domain model

**Files:**
- Modify: `config/actions/resource_import.py`
- Create: `config/actions/import_normalizer.py`
- Create: `tests/unit/portal/test_importer_normalization.py`

**Step 1: Write the failing test**

```python
import pytest

from config.actions.resource_import import import_resource_xml
from config.data.models import CostItem, CostPeriod, Invoice, Reservation, Source

pytestmark = pytest.mark.django_db


def test__normalize__repeated_invoice_header__is_deduplicated(xml_document, source):
    import_resource_xml(xml_document(), source)

    invoice = Invoice.objects.get()
    assert invoice.invoice_number == "10000"
    assert invoice.cost_items.count() == 2


def test__normalize__xml_rows__are_linked(xml_document, source):
    result = import_resource_xml(xml_document(), source)

    assert result.counts["resources"] == 2
    assert CostPeriod.objects.count() == 2
    assert CostItem.objects.count() == 2
    assert Reservation.objects.count() == 1
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/portal/test_importer_normalization.py -v`

Expected: FAIL with `ModuleNotFoundError: config.actions.import_normalizer`.

**Step 3: Implement `normalize` in `config/actions/import_normalizer.py`**

```python
from decimal import Decimal
from xml.etree import ElementTree as ET

from config.data.models import (
    CostItem,
    CostPeriod,
    Import,
    Invoice,
    Reservation,
    Resource,
    ResourceIdentifier,
)

NS = "{https://opencost.de}"


def _text(element: ET.Element, path: str) -> str:
    found = element.find(path)
    return found.text.strip() if found is not None and found.text else ""


def normalize(record: Import, root: ET.Element) -> dict[str, int]:
    counts = {"resources": 0, "invoices": 0, "cost_items": 0, "reservations": 0}
    invoice_cache: dict[tuple[str, str], Invoice] = {}

    for resource_element in root.findall(f"{NS}resource"):
        resource = Resource.objects.create(
            import_record=record,
            resource_name=_text(resource_element, f"{NS}resource_name"),
            resource_type=_text(resource_element, f"{NS}resource_type"),
            medium=_text(resource_element, f"{NS}medium"),
            scope=_text(resource_element, f"{NS}scope"),
            vendor=_text(resource_element, f"{NS}vendor"),
        )
        counts["resources"] += 1

        for identifier in resource_element.findall(
            f"{NS}resource_identifiers/{NS}identifier"
        ):
            ResourceIdentifier.objects.create(
                resource=resource,
                value=_text(identifier, f"{NS}value"),
                type=_text(identifier, f"{NS}type"),
            )

        cost_data = resource_element.find(f"{NS}cost_data")
        groups = (
            cost_data.findall(f"{NS}invoice_group") if cost_data is not None else []
        )
        for group in groups:
            period = CostPeriod.objects.create(
                resource=resource,
                group_id=_text(group, f"{NS}group_id"),
                period_from=_text(group, f"{NS}invoices_period/{NS}from"),
                period_to=_text(group, f"{NS}invoices_period/{NS}to"),
            )
            for invoice_element in group.findall(f"{NS}invoice"):
                number = _text(invoice_element, f"{NS}invoice_number")
                creditor = _text(invoice_element, f"{NS}creditor")
                currency = _text(
                    invoice_element, f"{NS}amount_invoice/{NS}currency"
                )
                amount_paid_nodes = invoice_element.findall(
                    f"{NS}amounts_paid/{NS}amount_paid"
                )
                if not currency and amount_paid_nodes:
                    currency = _text(amount_paid_nodes[0], f"{NS}currency")

                key = (creditor, number)
                invoice = invoice_cache.get(key) if number else None
                if invoice is None:
                    invoice = Invoice.objects.create(
                        import_record=record,
                        invoice_number=number,
                        creditor=creditor,
                        currency=currency,
                        invoice_date=_text(invoice_element, f"{NS}dates/{NS}invoice"),
                        paid_date=_text(invoice_element, f"{NS}dates/{NS}paid"),
                    )
                    counts["invoices"] += 1
                    if number:
                        invoice_cache[key] = invoice

                for amount_paid in amount_paid_nodes:
                    CostItem.objects.create(
                        period=period,
                        invoice=invoice,
                        currency=_text(amount_paid, f"{NS}currency"),
                        amount=Decimal(_text(amount_paid, f"{NS}amount")),
                        cost_type=_text(amount_paid, f"{NS}cost_type"),
                        vat=(
                            Decimal(_text(amount_paid, f"{NS}vat"))
                            if _text(amount_paid, f"{NS}vat")
                            else None
                        ),
                    )
                    counts["cost_items"] += 1

        reserved = resource_element.find(f"{NS}amounts_reserved")
        reserved_amounts = (
            reserved.findall(f"{NS}amount_reserved") if reserved is not None else []
        )
        for amount in reserved_amounts:
            Reservation.objects.create(
                import_record=record,
                resource=resource,
                currency=_text(amount, f"{NS}currency"),
                amount=Decimal(_text(amount, f"{NS}amount")),
                cost_type=_text(amount, f"{NS}cost_type"),
                fiscal_year_code=_text(amount, f"{NS}fiscal_year"),
            )
            counts["reservations"] += 1

    return counts
```

Add the fixture `xml_document` and `source` in `tests/unit/portal/conftest.py`. The document contains two resources sharing one paid invoice number `10000`, one reservation, and institution matching the source.

```python
import pytest

from config.data.models import Source


@pytest.fixture
def source():
    return Source.objects.create(
        kind=Source.Kind.FOLIO,
        name="folio-diku",
        institution_name="Example Library",
    )


@pytest.fixture
def xml_document():
    def factory():
        return """<data xmlns="https://opencost.de">
  <resource>
    <resource_name>Book A</resource_name>
    <resource_type>book</resource_type>
    <medium>print</medium>
    <institution><name><value>Example Library</value><type>full</type></name></institution>
    <cost_data><invoice_group>
      <group_id>FY2026</group_id>
      <invoices_period><from>2026-01-01</from><to>2026-12-31</to></invoices_period>
      <invoice>
        <amount_invoice><currency>EUR</currency><amount>120</amount></amount_invoice>
        <invoice_number>10000</invoice_number>
        <creditor>De Gruyter</creditor>
        <dates><invoice>2026-02-01</invoice><paid>2026-02-05</paid></dates>
        <amounts_paid><amount_paid>
          <currency>EUR</currency><amount>120</amount><cost_type>one-off purchase</cost_type>
        </amount_paid></amounts_paid>
      </invoice>
    </invoice_group></cost_data>
    <amounts_reserved><amount_reserved>
      <currency>USD</currency><amount>50</amount><cost_type>subscription</cost_type><fiscal_year>FY2026</fiscal_year>
    </amount_reserved></amounts_reserved>
  </resource>
  <resource>
    <resource_name>Book B</resource_name>
    <resource_type>book</resource_type>
    <medium>print</medium>
    <institution><name><value>Example Library</value><type>full</type></name></institution>
    <cost_data><invoice_group>
      <group_id>FY2026</group_id>
      <invoices_period><from>2026-01-01</from><to>2026-12-31</to></invoices_period>
      <invoice>
        <amount_invoice><currency>EUR</currency><amount>120</amount></amount_invoice>
        <invoice_number>10000</invoice_number>
        <creditor>De Gruyter</creditor>
        <dates><invoice>2026-02-01</invoice><paid>2026-02-05</paid></dates>
        <amounts_paid><amount_paid>
          <currency>EUR</currency><amount>120</amount><cost_type>one-off purchase</cost_type>
        </amount_paid></amounts_paid>
      </invoice>
    </invoice_group></cost_data>
  </resource>
</data>""".encode()

    return factory
```

**Step 4: Run all importer tests**

Run: `uv run pytest tests/unit/portal/test_importer_snapshot.py tests/unit/portal/test_importer_normalization.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add config/actions/resource_import.py \
  config/actions/import_normalizer.py tests/unit/portal/conftest.py \
  tests/unit/portal/test_importer_normalization.py
git commit -m "feat(actions): normalize invoices, periods, cost items and reservations"
```

---

### Task 19: Add sync configuration, service, and single-flight lock

**Files:**
- Create: `config/actions/folio_settings.py`
- Create: `config/actions/folio_ports.py`
- Create: `config/actions/folio_adapter.py`
- Create: `config/actions/folio_sync.py`
- Create: `tests/unit/portal/test_folio_sync.py`

**Step 1: Write the failing tests**

```python
from contextlib import contextmanager
from pathlib import Path

import pytest

from config.actions import folio_sync
from config.actions.folio_settings import SyncSettings
from config.data.models import Import, Resource, Source

pytestmark = pytest.mark.django_db


def settings() -> SyncSettings:
    return SyncSettings(
        folio_base_url="http://folio.test",
        folio_tenant="diku",
        folio_username="u",
        folio_password="p",
        institution_name="Example Library",
        institution_name_type="full",
        institution_id_value="lib-1",
        institution_id_type="ror",
        source_name="folio-diku",
        mapping_path=Path("config/ibis-mapping.yaml"),
        schema_path=Path("docs/xsd/opencost_ibis.xsd"),
    )


def builder(xml_document):
    return lambda settings: (xml_document(), [])


@contextmanager
def unlocked(source_id):
    yield


def test__sync__missing_source__is_created(xml_document):
    folio_sync.sync_module1(
        settings(), builder=builder(xml_document), lock_factory=unlocked
    )

    assert Source.objects.filter(kind=Source.Kind.FOLIO, name="folio-diku").exists()


def test__sync__valid_xml__is_imported(xml_document):
    summary = folio_sync.sync_module1(
        settings(), builder=builder(xml_document), lock_factory=unlocked
    )

    source = Source.objects.get(kind=Source.Kind.FOLIO, name="folio-diku")
    assert summary.status == "imported"
    assert summary.counts["resources"] == 2
    assert Import.objects.filter(
        source=source, status=Import.Status.ACTIVE
    ).count() == 1
    assert Resource.objects.filter(import_record__source=source).count() == 2


def test__source_lock__second_run_aborts(monkeypatch):
    monkeypatch.setattr(folio_sync, "_acquire_lock", lambda source_id: False)

    with pytest.raises(folio_sync.SyncInProgress):
        with folio_sync.source_lock(1):
            pass


def test__source_lock__release_on_exception(monkeypatch):
    released: list[int] = []
    monkeypatch.setattr(folio_sync, "_acquire_lock", lambda source_id: True)
    monkeypatch.setattr(folio_sync, "_release_lock", released.append)

    with pytest.raises(RuntimeError, match="boom"):
        with folio_sync.source_lock(1):
            raise RuntimeError("boom")

    assert released == [1]
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/portal/test_folio_sync.py -v`

Expected: FAIL with `ModuleNotFoundError`.

**Step 3: Implement configuration, service, and lock**

`config/actions/folio_settings.py` (portal-owned, primitive fields, no plugin imports):

```python
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings


@dataclass(frozen=True)
class SyncSettings:
    folio_base_url: str
    folio_tenant: str
    folio_username: str
    folio_password: str
    institution_name: str
    institution_name_type: str
    institution_id_value: str
    institution_id_type: str
    source_name: str
    mapping_path: Path
    schema_path: Path

    @classmethod
    def from_env(
        cls,
        source_name: str | None = None,
        mapping_path: str | None = None,
    ) -> "SyncSettings":
        return cls(
            folio_base_url=os.environ["FOLIO_BASE_URL"],
            folio_tenant=os.environ["FOLIO_TENANT"],
            folio_username=os.environ["FOLIO_USERNAME"],
            folio_password=os.environ["FOLIO_PASSWORD"],
            institution_name=os.environ["IBIS_INSTITUTION_NAME"],
            institution_name_type=os.environ.get(
                "IBIS_INSTITUTION_NAME_TYPE", "full"
            ),
            institution_id_value=os.environ.get("IBIS_INSTITUTION_ID_VALUE", ""),
            institution_id_type=os.environ.get("IBIS_INSTITUTION_ID_TYPE", ""),
            source_name=source_name or os.environ.get("IBIS_SOURCE_NAME", "folio"),
            mapping_path=Path(
                mapping_path
                or os.environ.get("IBIS_MAPPING_FILE", "config/ibis-mapping.yaml")
            ),
            schema_path=Path(
                os.environ.get(
                    "IBIS_SCHEMA_FILE",
                    Path(settings.BASE_DIR) / "docs" / "xsd" / "opencost_ibis.xsd",
                )
            ),
        )
```

`config/actions/folio_ports.py`:

```python
from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Protocol

from config.actions.folio_settings import SyncSettings
from config.actions.resource_import import ImportResult
from config.data.models import Source


class XmlBuilder(Protocol):
    def __call__(self, settings: SyncSettings) -> tuple[bytes, list[str]]: ...


class XmlImporter(Protocol):
    def __call__(self, raw_xml: bytes, source: Source) -> ImportResult: ...


class LockFactory(Protocol):
    def __call__(self, source_id: int) -> AbstractContextManager[None]: ...
```

`config/actions/folio_adapter.py` (the only portal module importing `ibis_folio`):

```python
from __future__ import annotations

from ibis_folio.config import FolioConfig
from ibis_folio.mapping import MappingConfig
from ibis_folio.pipeline import build_resource_xml as build_plugin_resource_xml
from ibis_opencost.model import Institution
from ibis_opencost.vocab import InstitutionIdType, InstitutionNameType

from config.actions.folio_settings import SyncSettings


def build_resource_xml(settings: SyncSettings) -> tuple[bytes, list[str]]:
    config = FolioConfig(
        base_url=settings.folio_base_url,
        tenant=settings.folio_tenant,
        username=settings.folio_username,
        password=settings.folio_password,
    )
    institution = Institution(
        name=settings.institution_name,
        name_type=InstitutionNameType(settings.institution_name_type),
        id_value=settings.institution_id_value or None,
        id_type=(
            InstitutionIdType(settings.institution_id_type)
            if settings.institution_id_type
            else None
        ),
    )
    return build_plugin_resource_xml(
        config,
        MappingConfig.load(settings.mapping_path),
        institution,
        settings.schema_path,
    )
```

`config/actions/folio_sync.py`:

```python
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass

from django.db import connection

from config.actions.folio_ports import LockFactory, XmlBuilder, XmlImporter
from config.actions.folio_settings import SyncSettings
from config.actions.resource_import import ImportResult, import_resource_xml
from config.data.models import Source


class SyncInProgress(RuntimeError):
    pass


@dataclass(frozen=True)
class SyncSummary:
    source: str
    status: str
    counts: dict[str, int]
    warnings: tuple[str, ...]


def _acquire_lock(source_id: int) -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [source_id])
        return bool(cursor.fetchone()[0])


def _release_lock(source_id: int) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_unlock(%s)", [source_id])


@contextmanager
def source_lock(source_id: int):
    if not _acquire_lock(source_id):
        raise SyncInProgress(f"sync already running for source {source_id}")
    try:
        yield
    finally:
        _release_lock(source_id)


def sync_module1(
    settings: SyncSettings,
    *,
    builder: XmlBuilder,
    importer: XmlImporter = import_resource_xml,
    lock_factory: LockFactory = source_lock,
    source: Source | None = None,
) -> SyncSummary:
    if source is None:
        source, _ = Source.objects.get_or_create(
            kind=Source.Kind.FOLIO,
            name=settings.source_name,
            defaults={
                "tenant": settings.folio_tenant,
                "institution_name": settings.institution_name,
                "institution_name_type": settings.institution_name_type,
                "institution_id_value": settings.institution_id_value,
                "institution_id_type": settings.institution_id_type,
            },
        )
    source.tenant = settings.folio_tenant
    source.institution_name = settings.institution_name
    source.institution_name_type = settings.institution_name_type
    source.institution_id_value = settings.institution_id_value
    source.institution_id_type = settings.institution_id_type
    source.save()

    with lock_factory(source.pk):
        raw_xml, warnings = builder(settings)
        result: ImportResult = importer(raw_xml, source)

    return SyncSummary(
        source=source.name,
        status=result.status.value,
        counts=result.counts,
        warnings=tuple(warnings),
    )
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/portal/test_folio_sync.py -v`

Expected: PASS. The service test injects the builder and lock, so it proves orchestration and `Source` creation without monkeypatching plugin globals.

**Step 5: Stop — do not commit**

```bash
git add config/actions/folio_settings.py config/actions/folio_ports.py \
  config/actions/folio_adapter.py config/actions/folio_sync.py \
  tests/unit/portal/test_folio_sync.py
git commit -m "feat(actions): add sync settings, ports, adapter and single-flight service"
```

---

### Task 20: Add the `sync_module1` management command

**Files:**
- Create: `config/interfaces/management_commands/__init__.py`
- Create: `config/interfaces/management_commands/apps.py`
- Create: `config/interfaces/management_commands/management/__init__.py`
- Create: `config/interfaces/management_commands/management/commands/__init__.py`
- Create: `config/interfaces/management_commands/management/commands/sync_module1.py`
- Modify: `config/settings.py`
- Create: `tests/unit/portal/test_command.py`

**Step 1: Write the failing test**

```python
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

from config.actions.folio_settings import SyncSettings
from config.data.models import Source

pytestmark = pytest.mark.django_db

COMMAND = "config.interfaces.management_commands.management.commands.sync_module1"


def settings() -> SyncSettings:
    return SyncSettings(
        folio_base_url="http://folio.test",
        folio_tenant="diku",
        folio_username="u",
        folio_password="p",
        institution_name="Example Library",
        institution_name_type="full",
        institution_id_value="lib-1",
        institution_id_type="ror",
        source_name="folio-diku",
        mapping_path=Path("config/ibis-mapping.yaml"),
        schema_path=Path("docs/xsd/opencost_ibis.xsd"),
    )


def test__command__prints_counts(xml_document, monkeypatch):
    monkeypatch.setattr(
        f"{COMMAND}.SyncSettings.from_env", lambda **kwargs: settings()
    )
    monkeypatch.setattr(
        f"{COMMAND}.build_resource_xml",
        lambda settings: (xml_document(), []),
    )

    out = StringIO()
    call_command("sync_module1", "--source", "folio-diku", stdout=out)

    assert "folio-diku" in out.getvalue()
    assert "resources=2" in out.getvalue()
    assert "reservations=1" in out.getvalue()
    assert Source.objects.filter(kind=Source.Kind.FOLIO, name="folio-diku").exists()
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/portal/test_command.py -v`

Expected: FAIL with `Unknown command: 'sync_module1'`.

**Step 3: Implement the command**

`config/interfaces/management_commands/apps.py`:

```python
from django.apps import AppConfig


class ManagementCommandsConfig(AppConfig):
    name = "config.interfaces.management_commands"
    label = "management_commands"
```

Add the interface app to `config/settings.py` so Django discovers the command:

```python
    "config.interfaces.management_commands",
```

`config/interfaces/management_commands/management/commands/sync_module1.py`:

```python
from django.core.management.base import BaseCommand

from config.actions.folio_adapter import build_resource_xml
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import sync_module1


class Command(BaseCommand):
    help = "Synchronize one FOLIO source into IBIS Module 1."

    def add_arguments(self, parser):
        parser.add_argument("--source", default=None)
        parser.add_argument("--mapping", default=None)

    def handle(self, *args, **options):
        settings = SyncSettings.from_env(
            source_name=options["source"], mapping_path=options["mapping"]
        )
        summary = sync_module1(settings, builder=build_resource_xml)
        counts = " ".join(
            f"{name}={value}" for name, value in sorted(summary.counts.items())
        )
        self.stdout.write(f"{summary.source}: {summary.status} {counts}".strip())
        for warning in summary.warnings:
            self.stdout.write(f"  warning: {warning}")
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/portal/test_command.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add config/interfaces/management_commands config/settings.py \
  tests/unit/portal/test_command.py
git commit -m "feat(interfaces): add sync_module1 management command"
```

## Phase C — Dashboard and verification

### Task 21: Render the Module 1 dashboard

**Files:**
- Create: `config/readers/__init__.py`
- Create: `config/readers/module_1.py`
- Modify: `config/interfaces/http/views.py`
- Modify: `config/interfaces/http/urls.py`
- Create: `config/interfaces/http/templates/module_1.html`
- Create: `tests/unit/portal/test_module_1_view.py`

**Step 1: Write the failing test**

```python
from decimal import Decimal

import pytest
from django.urls import reverse

from config.data.models import (
    CostItem,
    CostPeriod,
    Import,
    Invoice,
    Reservation,
    Resource,
    Source,
)

pytestmark = pytest.mark.django_db


def build_import(source, resource_type, amount, status=Import.Status.ACTIVE):
    record = Import.objects.create(
        source=source, raw_xml="<data/>", content_hash=f"{source.name}-{status}", status=status
    )
    resource = Resource.objects.create(
        import_record=record,
        resource_name="Book A",
        resource_type=resource_type,
        medium="print",
    )
    period = CostPeriod.objects.create(
        resource=resource,
        group_id="FY2026",
        period_from="2026-01-01",
        period_to="2026-12-31",
    )
    invoice = Invoice.objects.create(
        import_record=record,
        invoice_number="10000",
        creditor="De Gruyter",
        currency="EUR",
        invoice_date="2026-02-01",
    )
    CostItem.objects.create(
        period=period,
        invoice=invoice,
        currency="EUR",
        amount=Decimal(amount),
        cost_type="one-off purchase",
    )
    return record, resource


def test__module_1__aggregates_only_active_imports(client):
    active_source = Source.objects.create(
        kind=Source.Kind.FOLIO, name="active", institution_name="Example Library"
    )
    replaced_source = Source.objects.create(
        kind=Source.Kind.FOLIO, name="replaced", institution_name="Example Library"
    )
    _, active_resource = build_import(active_source, "book", "120.00")
    build_import(replaced_source, "database", "999.00", status=Import.Status.REPLACED)
    Reservation.objects.create(
        import_record=active_resource.import_record,
        resource=active_resource,
        currency="USD",
        amount=Decimal("200.00"),
        cost_type="subscription",
        fiscal_year_code="FY2026",
    )

    response = client.get(reverse("module-1"))

    assert response.status_code == 200
    content = response.content.decode()
    assert "120" in content
    assert "200" in content
    assert "999" not in content
    assert "book" in content
    assert "database" not in content
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/portal/test_module_1_view.py -v`

Expected: FAIL because `/module-1/` still renders the placeholder.

**Step 3: Implement reporting, view, URL and template**

`config/readers/module_1.py` (query use case, no HTTP):

```python
from decimal import Decimal

from django.db.models import Max, Q, Sum

from config.data.models import CostItem, Import, Reservation, Resource, Source
from ibis_opencost.vocab import ResourceType


def module_1_report() -> dict:
    active_imports = Import.objects.filter(status=Import.Status.ACTIVE)
    resources = Resource.objects.filter(import_record__in=active_imports)
    costs = CostItem.objects.filter(period__resource__import_record__in=active_imports)
    reservations = Reservation.objects.filter(import_record__in=active_imports)

    paid_rows = {
        row["currency"]: row
        for row in costs.values("currency").annotate(total=Sum("amount"), vat=Sum("vat"))
    }
    reserved_rows = {
        row["currency"]: row["total"]
        for row in reservations.values("currency").annotate(total=Sum("amount"))
    }
    currencies = sorted(set(paid_rows) | set(reserved_rows))
    cards = [
        {
            "currency": currency,
            "paid": paid_rows.get(currency, {}).get("total") or Decimal("0"),
            "vat": paid_rows.get(currency, {}).get("vat"),
            "reserved": reserved_rows.get(currency) or Decimal("0"),
        }
        for currency in currencies
    ]

    breakdown = (
        costs.values("period__resource__resource_type", "period__resource__medium")
        .annotate(total=Sum("amount"))
        .order_by("period__resource__resource_type", "period__resource__medium")
    )
    total_resources = resources.count()
    other_resources = resources.filter(resource_type=ResourceType.OTHER.value).count()
    other_share = (
        round(other_resources / total_resources * 100, 1) if total_resources else None
    )
    sources = Source.objects.filter(kind=Source.Kind.FOLIO).order_by("name")
    active_sources = (
        Source.objects.filter(
            kind=Source.Kind.FOLIO, imports__status=Import.Status.ACTIVE
        )
        .distinct()
        .annotate(
            last_run=Max(
                "imports__uploaded_at",
                filter=Q(imports__status=Import.Status.ACTIVE),
            )
        )
        .order_by("name")
    )
    return {
        "sources": sources,
        "active_sources": active_sources,
        "cards": cards,
        "breakdown": breakdown,
        "total_resources": total_resources,
        "other_share": other_share,
    }
```

Replace `config/interfaces/http/views.py` with:

```python
from django.shortcuts import render

from config.readers.module_1 import module_1_report

PAGES = {
    "module-2": "Publication production",
    "module-4": "Infrastructure & operations",
    "sources": "Data sources",
    "import": "Import & data quality",
    "reports": "Reports",
}


def dashboard(request):
    return render(request, "dashboard.html", {"nav_active": "overview", "page_title": "Overview"})


def placeholder(request, key):
    return render(request, "placeholder.html", {"nav_active": key, "page_title": PAGES[key]})


def module_1(request):
    context = {"nav_active": "module-1", "page_title": "Information provision"}
    context.update(module_1_report())
    return render(request, "module_1.html", context)
```

Update `config/interfaces/http/urls.py`:

```python
    path("module-1/", views.module_1, name="module-1"),
```

Keep the other placeholder routes.

Create `config/interfaces/http/templates/module_1.html`:

```html
{% extends "base.html" %}
{% block content %}
    <header class="flex flex-col justify-between gap-5 border-b border-stone-200 pb-6 sm:flex-row sm:items-end">
        <div>
            <h1 class="mt-2 text-2xl font-semibold tracking-tight sm:text-[30px]">Information provision</h1>
            <p class="mt-1 text-sm text-stone-600">
                Read-only projection of FOLIO acquisition costs.
            </p>
            <p class="mt-1 text-sm text-stone-600">
                {{ active_sources|length }} active FOLIO source{{ active_sources|length|pluralize }}.
                {% for record in active_sources %}
                    {{ record.name }}: {{ record.last_run|date:"Y-m-d H:i" }}{% if not forloop.last %}, {% endif %}
                {% endfor %}
            </p>
        </div>
    </header>

    <section class="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {% for card in cards %}
            <article class="rounded-xl border border-stone-200 bg-white p-5 shadow-sm">
                <p class="text-xs font-semibold uppercase tracking-wide text-stone-500">{{ card.currency }}</p>
                <dl class="mt-3 space-y-1 text-sm">
                    <div class="flex justify-between"><dt>Paid</dt><dd>{{ card.paid }}</dd></div>
                    <div class="flex justify-between"><dt>VAT</dt><dd>{% if card.vat is None %}—{% else %}{{ card.vat }}{% endif %}</dd></div>
                    <div class="flex justify-between"><dt>Reserved</dt><dd>{{ card.reserved }}</dd></div>
                </dl>
            </article>
        {% empty %}
            <p class="text-sm text-stone-600">No active imports yet.</p>
        {% endfor %}
    </section>

    <section class="mt-6 rounded-xl border border-stone-200 bg-white p-5 shadow-sm">
        <h2 class="text-base font-semibold">Paid costs by resource type and medium</h2>
        {% if breakdown %}
            <table class="mt-4 w-full text-left text-sm">
                <thead class="text-stone-500">
                    <tr><th class="py-2">Resource type</th><th class="py-2">Medium</th><th class="py-2 text-right">Amount</th></tr>
                </thead>
                <tbody>
                    {% for row in breakdown %}
                        <tr class="border-t border-stone-100">
                            <td class="py-2">{{ row.period__resource__resource_type }}</td>
                            <td class="py-2">{{ row.period__resource__medium }}</td>
                            <td class="py-2 text-right">{{ row.total }}</td>
                        </tr>
                    {% endfor %}
                </tbody>
            </table>
        {% else %}
            <p class="mt-2 text-sm text-stone-600">No paid costs in the active imports.</p>
        {% endif %}
    </section>

    <p class="mt-4 text-sm text-stone-600">
        {{ total_resources }} resources{% if other_share is not None %}, {{ other_share }}% unclassified{% endif %}.
    </p>
{% endblock content %}
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/portal/test_module_1_view.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add config/readers/module_1.py config/readers/__init__.py \
  config/interfaces/http/views.py config/interfaces/http/urls.py \
  config/interfaces/http/templates/module_1.html tests/unit/portal/test_module_1_view.py
git commit -m "feat(ui): add read-only module 1 dashboard"
```

---

### Task 22: Add the sync button

**Files:**
- Modify: `config/interfaces/http/views.py`
- Modify: `config/interfaces/http/urls.py`
- Modify: `config/interfaces/http/templates/module_1.html`
- Create: `tests/unit/portal/test_sync_button.py`

**Step 1: Write the failing test**

```python
import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from config.actions import folio_sync
from config.data.models import Source

pytestmark = pytest.mark.django_db


def test__sync_button__success__redirects_with_counts(client, monkeypatch):
    source = Source.objects.create(
        kind=Source.Kind.FOLIO, name="folio-diku", institution_name="Example Library"
    )
    monkeypatch.setattr(
        "config.interfaces.http.views.SyncSettings.from_env",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(
        "config.interfaces.http.views.sync_module1",
        lambda settings, **kwargs: folio_sync.SyncSummary(
            source=kwargs["source"].name,
            status="imported",
            counts={"resources": 9},
            warnings=(),
        ),
    )

    response = client.post(reverse("module-1-sync"), {"source_id": source.pk})

    assert response.status_code == 302
    messages = [str(message) for message in get_messages(response.wsgi_request)]
    assert any("resources=9" in message for message in messages)
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/portal/test_sync_button.py -v`

Expected: FAIL with `NoReverseMatch`.

**Step 3: Implement the sync view and form**

Add to `config/interfaces/http/views.py`:

```python
from django.contrib import messages
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect

from config.actions.folio_adapter import build_resource_xml
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import SyncInProgress, sync_module1
from config.data.models import Source


def sync_module_1(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    source = get_object_or_404(Source, pk=request.POST.get("source_id"))
    try:
        settings = SyncSettings.from_env(source_name=source.name)
        summary = sync_module1(
            settings, source=source, builder=build_resource_xml
        )
    except SyncInProgress as error:
        messages.error(request, str(error))
    except Exception as error:  # noqa: BLE001 - surface operator-facing error
        messages.error(request, f"Sync failed: {error}")
    else:
        counts = " ".join(
            f"{name}={value}" for name, value in sorted(summary.counts.items())
        )
        message = f"{summary.source}: {summary.status} {counts}".strip()
        if summary.warnings:
            message += f" ({len(summary.warnings)} warnings — see logs)"
        messages.success(request, message)
    return redirect("module-1")
```

Add the URL:

```python
    path("module-1/sync/", views.sync_module_1, name="module-1-sync"),
```

Add the form block to the header of `module_1.html`:

```html
        <div class="flex flex-wrap gap-2">
            {% for record in sources %}
                <form method="post" action="{% url 'module-1-sync' %}">
                    {% csrf_token %}
                    <input type="hidden" name="source_id" value="{{ record.source_id }}">
                    <button class="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white">
                        Sync {{ record.source.name }}
                    </button>
                </form>
            {% endfor %}
        </div>
```

Add a messages block to `config/interfaces/http/templates/base.html` just inside the main content area, or render messages in `module_1.html`:

```html
    {% if messages %}
        <ul class="mt-4 space-y-1 text-sm">
            {% for message in messages %}
                <li class="rounded border border-stone-200 bg-white px-3 py-2">{{ message }}</li>
            {% endfor %}
        </ul>
    {% endif %}
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/portal/test_sync_button.py -v`

Expected: PASS.

**Step 5: Stop — do not commit**

```bash
git add config/interfaces/http/views.py config/interfaces/http/urls.py \
  config/interfaces/http/templates/module_1.html config/interfaces/http/templates/base.html \
  tests/unit/portal/test_sync_button.py
git commit -m "feat(ui): add module 1 sync button"
```

---

### Task 23: Add integration-test harness and end-to-end sync test

**Files:**
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/conftest.py`
- Create: `tests/integration/folio_api.py`
- Create: `tests/integration/test_folio_sync.py`

**Step 1: Write the failing test**

`tests/integration/conftest.py`:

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

`tests/integration/folio_api.py`:

```python
from __future__ import annotations

import os
import uuid

import httpx


def base_url() -> str:
    return os.environ["FOLIO_TEST_BASE_URL"].rstrip("/")


def tenant() -> str:
    return os.environ.get("FOLIO_TEST_TENANT", "diku")


def credentials() -> tuple[str, str]:
    return (
        os.environ.get("FOLIO_TEST_USERNAME", "diku_admin"),
        os.environ.get("FOLIO_TEST_PASSWORD", "admin"),
    )


class FolioApi:
    def __init__(self) -> None:
        self.client = httpx.Client(base_url=base_url(), timeout=30.0)
        username, password = credentials()
        response = self.client.post(
            "/authn/login",
            json={"username": username, "password": password},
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

    def close(self) -> None:
        self.client.close()


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"
```

`tests/integration/test_folio_sync.py`:

```python
from __future__ import annotations

import os
from pathlib import Path

import pytest

from config.actions.folio_adapter import build_resource_xml
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import sync_module1
from config.data.models import CostItem, Source
from tests.integration.folio_api import FolioApi, unique

pytestmark = pytest.mark.integration


def test__sync__seeded_order_and_invoice__becomes_resource():
    api = FolioApi()
    vendor = api.post(
        "/organizations/organizations",
        {"name": unique("Vendor"), "code": unique("V"), "isVendor": True},
    )
    # The fresh stack already contains fiscal year, fund, material type,
    # acquisition method and location records; pick the first of each.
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
            "invoiceDate": "2026-11-23T00:00:00.000+00:00",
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

    settings = SyncSettings(
        folio_base_url=os.environ["FOLIO_TEST_BASE_URL"],
        folio_tenant=os.environ.get("FOLIO_TEST_TENANT", "diku"),
        folio_username=os.environ.get("FOLIO_TEST_USERNAME", "diku_admin"),
        folio_password=os.environ.get("FOLIO_TEST_PASSWORD", "admin"),
        institution_name=os.environ.get(
            "IBIS_TEST_INSTITUTION", "Integration Library"
        ),
        institution_name_type="full",
        institution_id_value="",
        institution_id_type="",
        source_name=unique("folio-test"),
        mapping_path=Path("config/ibis-mapping.yaml"),
        schema_path=Path("docs/xsd/opencost_ibis.xsd"),
    )
    summary = sync_module1(settings, builder=build_resource_xml)

    assert summary.status == "imported"
    assert summary.counts["resources"] >= 1
    source = Source.objects.get(kind=Source.Kind.FOLIO, name=settings.source_name)
    assert CostItem.objects.filter(period__resource__import_record__source=source).exists()
    api.close()
```

The exact FOLIO payloads may need small adjustments for the installed FOLIO version; the test must be run against the fresh stack, not the developer's instance.

**Step 2: Run test to verify it fails/skips**

Run: `uv run pytest tests/integration -m integration -v`

Expected without `FOLIO_TEST_BASE_URL`: SKIPPED. With a fresh stack: FAIL until the helper payloads are adjusted to the installed FOLIO version.

**Step 3: Adjust payloads against the fresh stack**

Start the fresh FOLIO stack, export:

```bash
export FOLIO_TEST_BASE_URL=http://localhost:8000
export FOLIO_TEST_TENANT=diku
export FOLIO_TEST_USERNAME=diku_admin
export FOLIO_TEST_PASSWORD=admin
```

Run the test, inspect FOLIO validation errors, and add only fields the stack requires. Do not weaken assertions.

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/integration -m integration -v`

Expected: PASS against the fresh stack.

**Step 5: Stop — do not commit**

```bash
git add tests/integration
git commit -m "test(integration): sync a seeded FOLIO order end to end"
```

---

### Task 24: Wire CI for unit and integration tiers

**Files:**
- Modify: `.github/workflows/ci.yml`
- Create: `.github/workflows/integration.yml`
- Modify: `README.md`

**Step 1: Write the failing check**

There is no test for workflow YAML. Use a command assertion instead:

Run:

```bash
uv run pytest -m "not integration" --collect-only -q
```

Expected: collects only unit tests; no `tests/integration` entries.

**Step 2: Update the unit CI job**

Change the test step in `.github/workflows/ci.yml` to:

```yaml
      - name: Run unit tests
        env:
          DATABASE_URL: postgres://ibis:ibis-password@localhost:5432/ibis
        run: uv run pytest -m "not integration"
```

**Step 3: Add the integration workflow**

Create `.github/workflows/integration.yml`:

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
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
      - name: Install dependencies
        run: uv sync --frozen
      - name: Run integration tests
        env:
          DATABASE_URL: ${{ secrets.IBIS_TEST_DATABASE_URL }}
          FOLIO_TEST_BASE_URL: ${{ secrets.FOLIO_TEST_BASE_URL }}
          FOLIO_TEST_TENANT: ${{ secrets.FOLIO_TEST_TENANT }}
          FOLIO_TEST_USERNAME: ${{ secrets.FOLIO_TEST_USERNAME }}
          FOLIO_TEST_PASSWORD: ${{ secrets.FOLIO_TEST_PASSWORD }}
        run: uv run pytest tests/integration -m integration
```

The fresh FOLIO stack itself is provisioned outside this job; the job only receives its URL. Without the secrets the tests skip.

**Step 4: Document configuration**

Append to `README.md`:

````markdown
## Module 1 FOLIO sync

Required environment variables:

- `FOLIO_BASE_URL`, `FOLIO_TENANT`, `FOLIO_USERNAME`, `FOLIO_PASSWORD`
- `IBIS_INSTITUTION_NAME`, optional `IBIS_INSTITUTION_NAME_TYPE`,
  `IBIS_INSTITUTION_ID_VALUE`, `IBIS_INSTITUTION_ID_TYPE`
- `IBIS_SOURCE_NAME` (default `folio`), `IBIS_MAPPING_FILE`
  (default `config/ibis-mapping.yaml`)

Run a sync:

```bash
uv run python manage.py sync_module1 --source folio-diku
```

The first run creates the `Source`; afterwards the Module 1 dashboard shows a
sync button. When Django runs in Docker, use
`FOLIO_BASE_URL=http://host.docker.internal:8000` for Kong — `localhost:8000`
inside the container is the container itself.

Integration tests require a fresh FOLIO stack and `FOLIO_TEST_BASE_URL`; they
are never part of the default test run.
````

**Step 5: Verify and commit**

Run: `uv run pytest -m "not integration" -q`

Expected: all unit tests pass.

```bash
git add .github/workflows/ci.yml .github/workflows/integration.yml README.md
git commit -m "ci: separate unit and integration test tiers"
```

---

### Task 25: Document Module 1 setup in the Zensical docs

**Files:**
- Create: `docs/module-1-folio.md`
- Modify: `docs/production.md`
- Modify: `zensical.toml`

**Step 1: Confirm the page is missing**

Run: `test -f docs/module-1-folio.md && echo exists || echo missing`

Expected: `missing`.

**Step 2: Write the page**

Create `docs/module-1-folio.md`:

````markdown
---
icon: lucide/plug
---

# Module 1 — FOLIO sync

IBIS reads acquisition data from FOLIO, maps it to the IBIS `resource` openCost
extension, validates the XML, and stores a read-only projection in the portal.
Each sync replaces only the rows of its own source; FOLIO remains the source of
truth.

## Prerequisites

- A running FOLIO/Eureka stack with Kong reachable from the IBIS container.
- A FOLIO tenant and a user allowed to read orders, invoices, finance and
  inventory data.
- The IBIS institution name that is written into every `resource`.
- The mapping file `config/ibis-mapping.yaml` (empty by default).

## Configuration

Set these environment variables for the IBIS deployment:

```bash
FOLIO_BASE_URL=http://host.docker.internal:8000
FOLIO_TENANT=diku
FOLIO_USERNAME=diku_admin
FOLIO_PASSWORD=...
IBIS_INSTITUTION_NAME="Example University Library"
IBIS_SOURCE_NAME=folio-diku
IBIS_MAPPING_FILE=config/ibis-mapping.yaml
```

When IBIS runs in Docker, use `host.docker.internal` (or the Docker gateway)
for Kong. `localhost:8000` inside the IBIS container points at the container
itself, not at FOLIO.

Keep credentials in the deployment secret store or `.envs/`; never commit them
and never paste them into the documentation.

## Mapping

`config/ibis-mapping.yaml` maps FOLIO vocabulary names to the IBIS vocabulary.
Without mappings, `resource_type` falls back to `other` and `scope` is omitted.

```yaml
resource_type:
  statistical_code:   {DATABASE: database}
  mode_of_issuance:   {serial: journal, "integrating resource": loose-leaf}
  instance_type:      {Text: book, "sound recording": av-medium}
  material_type:      {Buch: book, Mikroform: microform}
scope:
  fund_codes:         {KONSORT: consortial}
  acquisition_units:  {Verbund: consortial}
```

Keys are matched case-insensitively after trimming. Unknown target values fail
the sync before FOLIO is contacted.

## First sync

The first sync is a management command; it creates the `Source` row:

```bash
python manage.py sync_module1 --source folio-diku
```

Afterwards the Module 1 dashboard shows a sync button for every FOLIO source.
The command and the button share the same service and the same single-flight
lock.

## What is imported

- One `resource` per PO line that is on an approved order, has a paid invoice,
  or has an unreleased reservation.
- Only `Paid` invoices become `amounts_paid`; approved-but-unpaid invoices are
  not written as paid costs.
- `amounts_reserved` contains the remaining amount of unreleased encumbrances,
  per currency, cost type and fiscal year.
- Paid and reserved amounts are displayed separately and are never added.
- Amounts keep their source currency; IBIS does not convert currencies.

## Troubleshooting

- **401 / login fails:** check `FOLIO_BASE_URL`, tenant and credentials; Kong
  must be running.
- **Connection refused:** inside Docker, `localhost` is wrong; use
  `host.docker.internal`.
- **Institution mismatch:** the `institution` in the XML must match
  `Source.institution_name`.
- **No resources, only `other`:** the mapping file is empty or the FOLIO
  vocabulary names do not match.
- **Port conflict:** Kong commonly uses host port 8000; stop other services
  bound to it.
````

**Step 3: Link the page from production docs and navigation**

Append to `docs/production.md`:

```markdown
## Module 1: FOLIO sync

See [Module 1 — FOLIO sync](module-1-folio.md) for configuring the FOLIO
connection, the institution mapping and the first sync.
```

Add to `zensical.toml` navigation:

```toml
  { "Module 1 — FOLIO sync" = "module-1-folio.md" },
```

**Step 4: Build the documentation**

Run: `zensical build --clean`

Expected: build succeeds and `site/` contains the new page.

**Step 5: Stop — do not commit**






