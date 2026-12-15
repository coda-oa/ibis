from ibis_folio.client import JsonObject
from ibis_folio.mapper import map_records
from ibis_opencost.model import ContractData

from tests.unit.plugin.folio_builders import (
    APPROVAL_DATE,
    CONTRACT_ID,
    CONTRACT_ID_KEY,
    CONTRACT_ID_TYPE,
    CONTRACT_ID_TYPE_KEY,
    CONTRACT_PERIOD_END,
    CONTRACT_PERIOD_END_KEY,
    CONTRACT_PERIOD_START,
    CONTRACT_TAG_END,
    CONTRACT_TAG_ID,
    CONTRACT_TAG_ID_TYPE,
    CONTRACT_TAG_START,
    CONTRACT_TAGS,
    DEFAULT_MAPPING,
    INSTANCE_TITLE,
    INSTITUTION,
    contract_line,
    contract_order,
    snapshot,
)

INVALID_CONTRACT_ID_TYPE = "local"


def _tags_without(prefix: str) -> dict[str, list[str]]:
    return {"tagList": [tag for tag in CONTRACT_TAGS["tagList"] if not tag.startswith(prefix)]}


def _contract_records(
    *,
    line_overrides: dict[str, object] | None = None,
    order_overrides: dict[str, object] | None = None,
    fiscal_years: tuple[JsonObject, ...] | None = None,
):
    line_values = dict(line_overrides or {})
    order_values = dict(order_overrides or {})
    order_lines = (contract_line(**line_values),)
    composite_orders = (contract_order(**order_values),)
    if fiscal_years is None:
        folio_snapshot = snapshot(order_lines=order_lines, composite_orders=composite_orders)
    else:
        folio_snapshot = snapshot(
            order_lines=order_lines,
            composite_orders=composite_orders,
            fiscal_years=fiscal_years,
        )
    return map_records(folio_snapshot, DEFAULT_MAPPING, INSTITUTION)


def test__map__contract_with_required_tags__is_exported():
    records, warnings = _contract_records()

    assert warnings == []
    assert len(records) == 1
    contract = records[0]
    assert isinstance(contract, ContractData)
    assert contract.primary_identifier.value == CONTRACT_ID
    assert contract.primary_identifier.type == CONTRACT_ID_TYPE
    assert contract.participation_from == CONTRACT_PERIOD_START
    assert contract.participation_to == CONTRACT_PERIOD_END


def test__map__contract_without_id__warns_and_skips():
    records, warnings = _contract_records(
        line_overrides={"tags": _tags_without(f"{CONTRACT_TAG_ID}=")}
    )

    assert records == []
    assert any(CONTRACT_ID_KEY in warning for warning in warnings)


def test__map__contract_without_end_date__warns_and_skips():
    records, warnings = _contract_records(
        line_overrides={"tags": _tags_without(f"{CONTRACT_TAG_END}=")}
    )

    assert records == []
    assert any(CONTRACT_PERIOD_END_KEY in warning for warning in warnings)


def test__map__contract_with_invalid_id_type__warns_and_skips():
    tags = {
        "tagList": [
            tag
            if not tag.startswith(f"{CONTRACT_TAG_ID_TYPE}=")
            else f"{CONTRACT_TAG_ID_TYPE}={INVALID_CONTRACT_ID_TYPE}"
            for tag in CONTRACT_TAGS["tagList"]
        ]
    }
    records, warnings = _contract_records(line_overrides={"tags": tags})

    assert records == []
    assert any(CONTRACT_ID_TYPE_KEY in warning for warning in warnings)


def test__map__contract_start__falls_back_to_fiscal_year_start():
    records, _ = _contract_records(line_overrides={"tags": _tags_without(f"{CONTRACT_TAG_START}=")})

    contract = records[0]
    assert isinstance(contract, ContractData)
    assert contract.participation_from == CONTRACT_PERIOD_START


def test__map__contract_start__falls_back_to_approval_date():
    records, _ = _contract_records(
        line_overrides={"tags": _tags_without(f"{CONTRACT_TAG_START}=")},
        order_overrides={"approvalDate": f"{APPROVAL_DATE}T00:00:00.000+00:00"},
        fiscal_years=(),
    )

    contract = records[0]
    assert isinstance(contract, ContractData)
    assert contract.participation_from == APPROVAL_DATE


def test__map__contract_name__uses_title_fallback():
    records, _ = _contract_records(
        line_overrides={"titleOrPackage": ""},
    )

    contract = records[0]
    assert isinstance(contract, ContractData)
    assert contract.contract_name == INSTANCE_TITLE
