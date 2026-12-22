"""Seed idempotent baseline reference data in a FOLIO test stack.

Usage:
    FOLIO_TEST_BASE_URL=... FOLIO_TEST_TENANT=... \
    FOLIO_TEST_USERNAME=... FOLIO_TEST_PASSWORD=... \
    uv run python scripts/seed_folio_baseline.py
"""

import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.integration.folio_api import FolioApi, JsonObject  # noqa: E402

FISCAL_YEAR_CODE = "FY2026"
FISCAL_YEAR_NAME = "IBIS Test Fiscal Year 2026"
LEDGER_CODE = "IBIS-LEDGER"
LEDGER_NAME = "IBIS Test Ledger"
FUND_CODE = "IBIS-FUND"
FUND_NAME = "IBIS Test Fund"
BUDGET_NAME = "IBIS Test Budget FY2026"
MATERIAL_TYPE_NAME = "IBIS Test Material"
ACQUISITION_METHOD_VALUE = "IBIS Test Purchase"
LOCATION_CODE = "IBIS-LOCATION"
LOCATION_NAME = "IBIS Test Location"
INSTANCE_TYPE_NAME = "IBIS Test Instance Type"
MODE_NAME = "IBIS Test Mode"
STATISTICAL_CODE = "IBIS-STAT"
STATISTICAL_CODE_NAME = "IBIS Test Statistical Code"
ISBN_NAME = "ISBN"


def _first(api: FolioApi, path: str, key: str) -> JsonObject | None:
    payload = api.get(path, limit=1)
    records = payload.get(key, [])
    if isinstance(records, list) and records:
        first = records[0]
        return first if isinstance(first, dict) else None
    return None


def _ensure(
    api: FolioApi,
    path: str,
    key: str,
    lookup_field: str,
    lookup_value: str,
    payload: JsonObject,
    *,
    normalize: Callable[[str], str] = lambda value: value,
) -> JsonObject:
    data = api.get(path, limit=1000)
    records = data.get(key, [])
    if isinstance(records, list):
        for record in records:
            if not isinstance(record, dict):
                continue
            value = record.get(lookup_field)
            if isinstance(value, str) and normalize(value) == normalize(lookup_value):
                return record
    return api.post(path, payload)


def _ensure_fiscal_year(api: FolioApi) -> JsonObject:
    return _ensure(
        api,
        "/finance/fiscal-years",
        "fiscalYears",
        "code",
        FISCAL_YEAR_CODE,
        {
            "name": FISCAL_YEAR_NAME,
            "code": FISCAL_YEAR_CODE,
            "periodStart": "2026-01-01T00:00:00.000+00:00",
            "periodEnd": "2026-12-31T23:59:59.000+00:00",
            "currency": "USD",
        },
    )


def _ensure_ledger(api: FolioApi, fiscal_year: JsonObject) -> JsonObject:
    return _ensure(
        api,
        "/finance/ledgers",
        "ledgers",
        "code",
        LEDGER_CODE,
        {
            "name": LEDGER_NAME,
            "code": LEDGER_CODE,
            "fiscalYearOneId": fiscal_year["id"],
            "ledgerStatus": "Active",
            "currency": "USD",
        },
    )


def _ensure_fund(api: FolioApi, ledger: JsonObject) -> JsonObject:
    fund_type = _first(api, "/finance/fund-types", "fundTypes")
    fund_payload: JsonObject = {
        "name": FUND_NAME,
        "code": FUND_CODE,
        "ledgerId": ledger["id"],
        "fundStatus": "Active",
        "externalAccountNo": "IBIS-ACCOUNT",
    }
    if fund_type is not None:
        fund_payload["fundTypeId"] = fund_type["id"]
    response = _ensure(
        api,
        "/finance/funds",
        "funds",
        "code",
        FUND_CODE,
        {"groupIds": [], "fund": fund_payload},
    )
    nested = response.get("fund")
    return nested if isinstance(nested, dict) else response


def _ensure_budget(
    api: FolioApi,
    fund: JsonObject,
    fiscal_year: JsonObject,
) -> JsonObject:
    return _ensure(
        api,
        "/finance/budgets",
        "budgets",
        "name",
        BUDGET_NAME,
        {
            "name": BUDGET_NAME,
            "budgetStatus": "Active",
            "fundId": fund["id"],
            "fiscalYearId": fiscal_year["id"],
            "allocated": 1000.0,
            "allowableEncumbrance": 1000.0,
            "allowableExpenditure": 1000.0,
        },
    )


def _ensure_material_type(api: FolioApi) -> JsonObject:
    return _ensure(
        api,
        "/material-types",
        "mtypes",
        "name",
        MATERIAL_TYPE_NAME,
        {"name": MATERIAL_TYPE_NAME, "source": "local"},
    )


def _ensure_acquisition_method(api: FolioApi) -> JsonObject:
    return _ensure(
        api,
        "/orders/acquisition-methods",
        "acquisitionMethods",
        "value",
        ACQUISITION_METHOD_VALUE,
        {"value": ACQUISITION_METHOD_VALUE, "source": "User"},
    )


def _ensure_location_prerequisites(
    api: FolioApi,
) -> tuple[JsonObject, JsonObject, JsonObject, JsonObject]:
    institution = _first(api, "/location-units/institutions", "locinsts")
    if institution is None:
        institution = api.post(
            "/location-units/institutions",
            {"name": "IBIS Test Institution", "code": "IBIS-INST"},
        )
    campus = _first(api, "/location-units/campuses", "loccamps")
    if campus is None:
        campus = api.post(
            "/location-units/campuses",
            {
                "name": "IBIS Test Campus",
                "code": "IBIS-CAMPUS",
                "institutionId": institution["id"],
            },
        )
    library = _first(api, "/location-units/libraries", "loclibs")
    if library is None:
        library = api.post(
            "/location-units/libraries",
            {
                "name": "IBIS Test Library",
                "code": "IBIS-LIBRARY",
                "campusId": campus["id"],
            },
        )
    service_point = _first(api, "/service-points", "servicepoints")
    if service_point is None:
        service_point = api.post(
            "/service-points",
            {
                "name": "IBIS Test Service Point",
                "code": "IBIS-SP",
                "discoveryDisplayName": "IBIS Test Service Point",
            },
        )
    return institution, campus, library, service_point


def _ensure_location(api: FolioApi) -> JsonObject:
    existing = api.get("/locations", limit=1000)
    records = existing.get("locations", [])
    if isinstance(records, list):
        for record in records:
            if isinstance(record, dict) and record.get("code") == LOCATION_CODE:
                return record

    institution, campus, library, service_point = _ensure_location_prerequisites(api)
    return api.post(
        "/locations",
        {
            "name": LOCATION_NAME,
            "code": LOCATION_CODE,
            "discoveryDisplayName": LOCATION_NAME,
            "isActive": True,
            "institutionId": institution["id"],
            "campusId": campus["id"],
            "libraryId": library["id"],
            "primaryServicePoint": service_point["id"],
            "servicePointIds": [service_point["id"]],
        },
    )


def _ensure_instance_type(api: FolioApi) -> JsonObject:
    return _ensure(
        api,
        "/instance-types",
        "instanceTypes",
        "name",
        INSTANCE_TYPE_NAME,
        {
            "name": INSTANCE_TYPE_NAME,
            "code": "ibis-instance-type",
            "source": "local",
        },
    )


def _ensure_mode(api: FolioApi) -> JsonObject:
    return _ensure(
        api,
        "/modes-of-issuance",
        "issuanceModes",
        "name",
        MODE_NAME,
        {"name": MODE_NAME},
    )


def _ensure_statistical_code(api: FolioApi) -> JsonObject:
    code_type = _ensure(
        api,
        "/statistical-code-types",
        "statisticalCodeTypes",
        "code",
        "IBIS-STAT-TYPE",
        {
            "name": "IBIS Test Statistical Code Type",
            "code": "IBIS-STAT-TYPE",
            "source": "local",
        },
    )
    return _ensure(
        api,
        "/statistical-codes",
        "statisticalCodes",
        "code",
        STATISTICAL_CODE,
        {
            "name": STATISTICAL_CODE_NAME,
            "code": STATISTICAL_CODE,
            "statisticalCodeTypeId": code_type["id"],
            "source": "local",
        },
    )


def _ensure_identifier_type(api: FolioApi) -> JsonObject:
    return _ensure(
        api,
        "/identifier-types",
        "identifierTypes",
        "name",
        ISBN_NAME,
        {"name": ISBN_NAME, "source": "System"},
        normalize=str.casefold,
    )


def seed_baseline(api: FolioApi) -> dict[str, str]:
    fiscal_year = _ensure_fiscal_year(api)
    ledger = _ensure_ledger(api, fiscal_year)
    fund = _ensure_fund(api, ledger)
    budget = _ensure_budget(api, fund, fiscal_year)
    material_type = _ensure_material_type(api)
    acquisition_method = _ensure_acquisition_method(api)
    location = _ensure_location(api)
    instance_type = _ensure_instance_type(api)
    mode = _ensure_mode(api)
    statistical_code = _ensure_statistical_code(api)
    isbn_type = _ensure_identifier_type(api)

    return {
        "fiscal_year": fiscal_year["id"],
        "ledger": ledger["id"],
        "fund": fund["id"],
        "budget": budget["id"],
        "material_type": material_type["id"],
        "acquisition_method": acquisition_method["id"],
        "location": location["id"],
        "instance_type": instance_type["id"],
        "mode": mode["id"],
        "statistical_code": statistical_code["id"],
        "isbn_type": isbn_type["id"],
    }


def main() -> None:
    api = FolioApi()
    try:
        ids = seed_baseline(api)
    finally:
        api.close()
    for name, value in ids.items():
        print(f"{name}={value}")


if __name__ == "__main__":
    main()
