from typing import cast

import pytest
from scripts.seed_folio_baseline import (
    ACQUISITION_METHOD_VALUE,
    BUDGET_NAME,
    FISCAL_YEAR_CODE,
    FUND_CODE,
    INSTANCE_TYPE_NAME,
    ISBN_NAME,
    LEDGER_CODE,
    LOCATION_CODE,
    MATERIAL_TYPE_NAME,
    MODE_NAME,
    STATISTICAL_CODE,
    seed_baseline,
)

from tests.integration.folio_api import FolioApi, JsonObject

pytestmark = pytest.mark.integration


def _find(records: object, field: str, value: str) -> JsonObject:
    assert isinstance(records, list)
    for record in records:
        if isinstance(record, dict) and str(record.get(field, "")).casefold() == value.casefold():
            return cast(JsonObject, record)
    raise AssertionError(f"missing baseline record {field}={value}")


def test__baseline__seed_is_idempotent():
    api = FolioApi()
    try:
        first = seed_baseline(api)
        second = seed_baseline(api)
    finally:
        api.close()

    assert first == second


def test__baseline__seed_records_are_readable():
    api = FolioApi()
    try:
        assert _find(
            api.get("/finance/fiscal-years", limit=1000).get("fiscalYears"),
            "code",
            FISCAL_YEAR_CODE,
        )["id"]
        assert _find(
            api.get("/finance/ledgers", limit=1000).get("ledgers"),
            "code",
            LEDGER_CODE,
        )["id"]
        assert _find(
            api.get("/finance/funds", limit=1000).get("funds"),
            "code",
            FUND_CODE,
        )["id"]
        assert _find(
            api.get("/finance/budgets", limit=1000).get("budgets"),
            "name",
            BUDGET_NAME,
        )["id"]
        assert _find(
            api.get("/material-types", limit=1000).get("mtypes"),
            "name",
            MATERIAL_TYPE_NAME,
        )["id"]
        assert _find(
            api.get("/orders/acquisition-methods", limit=1000).get("acquisitionMethods"),
            "value",
            ACQUISITION_METHOD_VALUE,
        )["id"]
        assert _find(
            api.get("/locations", limit=1000).get("locations"),
            "code",
            LOCATION_CODE,
        )["id"]
        assert _find(
            api.get("/instance-types", limit=1000).get("instanceTypes"),
            "name",
            INSTANCE_TYPE_NAME,
        )["id"]
        assert _find(
            api.get("/modes-of-issuance", limit=1000).get("issuanceModes"),
            "name",
            MODE_NAME,
        )["id"]
        assert _find(
            api.get("/statistical-codes", limit=1000).get("statisticalCodes"),
            "code",
            STATISTICAL_CODE,
        )["id"]
        assert _find(
            api.get("/identifier-types", limit=1000).get("identifierTypes"),
            "name",
            ISBN_NAME,
        )["id"]
    finally:
        api.close()
