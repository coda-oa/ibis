from ibis_folio.mapper import map_records

from tests.unit.plugin.folio_builders import (
    CONTRACT_PERIOD_END_KEY,
    CONTRACT_TAG_END,
    CONTRACT_TAGS,
    DEFAULT_MAPPING,
    ENCUMBRANCE_STATUS_RELEASED,
    INSTITUTION,
    contract_line,
    contract_order,
    encumbrance,
    invoice_line,
    line,
    snapshot,
)

UNKNOWN_ADJUSTMENT_ID = "adj-unknown"


def _tags_without(prefix: str) -> dict[str, list[str]]:
    return {"tagList": [tag for tag in CONTRACT_TAGS["tagList"] if not tag.startswith(prefix)]}


def test__map__unreleased_encumbrance__warns_as_unrepresentable():
    records, warnings = map_records(
        snapshot(
            encumbrances=(encumbrance(),),
            invoices=(),
            invoice_lines=(),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert records == []
    assert any("unreleased encumbrance" in warning for warning in warnings)


def test__map__released_encumbrance__is_ignored():
    records, warnings = map_records(
        snapshot(
            encumbrances=(encumbrance(status=ENCUMBRANCE_STATUS_RELEASED),),
            invoices=(),
            invoice_lines=(),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert records == []
    assert warnings == []


def test__map__missing_encumbrance_status__warns():
    records, warnings = map_records(
        snapshot(
            encumbrances=(encumbrance(status=None),),
            invoices=(),
            invoice_lines=(),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert records == []
    assert any("encumbrance status" in warning for warning in warnings)


def test__map__duplicate_encumbrance_warnings__are_deduplicated():
    _, warnings = map_records(
        snapshot(
            encumbrances=(encumbrance(), encumbrance()),
            invoices=(),
            invoice_lines=(),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    messages = [warning for warning in warnings if "unreleased encumbrance" in warning]
    assert len(messages) == 1


def test__map__open_ended_contract__warns_and_skips():
    records, warnings = map_records(
        snapshot(
            order_lines=(contract_line(tags=_tags_without(f"{CONTRACT_TAG_END}=")),),
            composite_orders=(contract_order(),),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert records == []
    assert any(CONTRACT_PERIOD_END_KEY in warning for warning in warnings)


def test__map__publication_without_primary_id__warns_and_skips():
    records, warnings = map_records(
        snapshot(
            organizations=(),
            order_lines=(line(details={"productIds": []}),),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert records == []
    assert any("primary identifier" in warning for warning in warnings)


def test__map__invoice_with_unknown_adjustment__keeps_warning():
    adjustment = {
        "adjustmentId": UNKNOWN_ADJUSTMENT_ID,
        "type": "Amount",
        "value": 19.0,
        "prorate": False,
    }
    records, warnings = map_records(
        snapshot(
            invoice_lines=(
                invoice_line(
                    adjustments=[adjustment],
                    adjustmentsTotal=19.0,
                ),
            ),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert records == []
    assert any("unsupported adjustment" in warning for warning in warnings)
