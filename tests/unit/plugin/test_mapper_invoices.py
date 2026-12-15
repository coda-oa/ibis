from decimal import Decimal

from ibis_folio.mapper import map_records
from ibis_folio.mapping import MappingConfig
from ibis_opencost.model import ContractData, PublicationData
from ibis_opencost.vocab import PaymentStatus

from tests.unit.plugin.folio_builders import (
    CURRENCY,
    DEFAULT_MAPPING,
    FISCAL_YEAR_CODE,
    FISCAL_YEAR_END,
    FISCAL_YEAR_START,
    INSTITUTION,
    INVOICE_DATE,
    INVOICE_NUMBER,
    MATERIAL_TYPE_BOOK,
    PAYMENT_DATE,
    PUBLICATION_TYPE_BOOK,
    contract_line,
    contract_order,
    invoice,
    invoice_line,
    snapshot,
)

VAT_ADJUSTMENT_ID = "adj-vat"
VAT_7_ADJUSTMENT_ID = "vat-7"
VAT_19_ADJUSTMENT_ID = "vat-19"
UNMAPPED_ADJUSTMENT_ID = "adj-other"
ADJUSTMENT_TYPE_AMOUNT = "Amount"
INVOICE_LINE_7_ID = "invoice-line-7"
INVOICE_LINE_19_ID = "invoice-line-19"


def _vat_mapping(*adjustment_ids: str) -> MappingConfig:
    return MappingConfig(
        publication_type={"material_type": {MATERIAL_TYPE_BOOK: PUBLICATION_TYPE_BOOK}},
        vat_adjustment_ids=frozenset(adjustment_ids),
    )


def test__map__publication_invoice__uses_net_subtotal():
    records, _ = map_records(
        snapshot(
            invoices=(invoice(total=120.0, subTotal=120.0),),
            invoice_lines=(invoice_line(total=120.0, subTotal=100.0),),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    publication = records[0]
    assert isinstance(publication, PublicationData)
    invoice_data = publication.cost_data.invoices[0]
    assert invoice_data.amount_invoice == Decimal("120.0")
    assert invoice_data.amounts_paid[0].amount == Decimal("100.0")
    assert invoice_data.amounts_paid[0].vat is None


def test__map__publication_invoice__uses_configured_vat_adjustment():
    adjustment = {
        "adjustmentId": VAT_ADJUSTMENT_ID,
        "type": ADJUSTMENT_TYPE_AMOUNT,
        "value": 19.0,
        "prorate": False,
        "relationToTotal": "In addition to total",
    }
    records, _ = map_records(
        snapshot(
            invoices=(invoice(total=119.0, subTotal=100.0),),
            invoice_lines=(
                invoice_line(
                    total=119.0,
                    subTotal=100.0,
                    adjustments=[adjustment],
                    adjustmentsTotal=19.0,
                ),
            ),
        ),
        _vat_mapping(VAT_ADJUSTMENT_ID),
        INSTITUTION,
    )

    publication = records[0]
    assert isinstance(publication, PublicationData)
    amount = publication.cost_data.invoices[0].amounts_paid[0]
    assert amount.amount == Decimal("100.0")
    assert amount.vat == Decimal("19.0")


def test__map__invoice_with_multiple_vat_rates__keeps_them_per_line():
    vat_7 = {
        "adjustmentId": VAT_7_ADJUSTMENT_ID,
        "type": ADJUSTMENT_TYPE_AMOUNT,
        "value": 7.0,
        "prorate": False,
    }
    vat_19 = {
        "adjustmentId": VAT_19_ADJUSTMENT_ID,
        "type": ADJUSTMENT_TYPE_AMOUNT,
        "value": 19.0,
        "prorate": False,
    }
    records, warnings = map_records(
        snapshot(
            invoices=(invoice(total=219.0, subTotal=200.0),),
            invoice_lines=(
                invoice_line(
                    id=INVOICE_LINE_7_ID,
                    total=107.0,
                    subTotal=100.0,
                    adjustments=[vat_7],
                    adjustmentsTotal=7.0,
                ),
                invoice_line(
                    id=INVOICE_LINE_19_ID,
                    total=119.0,
                    subTotal=100.0,
                    adjustments=[vat_19],
                    adjustmentsTotal=19.0,
                ),
            ),
        ),
        _vat_mapping(VAT_7_ADJUSTMENT_ID, VAT_19_ADJUSTMENT_ID),
        INSTITUTION,
    )

    assert warnings == []
    publication = records[0]
    assert isinstance(publication, PublicationData)
    invoice_data = publication.cost_data.invoices[0]
    assert invoice_data.amount_invoice == Decimal("219.0")
    assert [(amount.amount, amount.vat) for amount in invoice_data.amounts_paid] == [
        (Decimal("100.0"), Decimal("7.0")),
        (Decimal("100.0"), Decimal("19.0")),
    ]


def test__map__invoice_with_unmapped_adjustment__warns_and_skips():
    adjustment = {
        "adjustmentId": UNMAPPED_ADJUSTMENT_ID,
        "type": ADJUSTMENT_TYPE_AMOUNT,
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
    assert any("adjustment" in warning for warning in warnings)


def test__map__paid_invoice__sets_payment_status_and_processing_date():
    records, _ = map_records(snapshot(), DEFAULT_MAPPING, INSTITUTION)

    publication = records[0]
    assert isinstance(publication, PublicationData)
    amount = publication.cost_data.invoices[0].amounts_paid[0]
    assert amount.payment_status == PaymentStatus.PAYMENT_COMPLETED
    assert amount.processing_date == PAYMENT_DATE


def test__map__contract_invoice__is_grouped_by_fiscal_year():
    records, _ = map_records(
        snapshot(
            order_lines=(contract_line(),),
            composite_orders=(contract_order(),),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    contract = records[0]
    assert isinstance(contract, ContractData)
    group = contract.cost_data.invoice_groups[0]
    assert group.group_id == FISCAL_YEAR_CODE
    assert group.invoices_period_from == FISCAL_YEAR_START
    assert group.invoices_period_to == FISCAL_YEAR_END
    assert group.invoices[0].currency == CURRENCY


def test__map__contract_invoice_without_fiscal_year__uses_invoice_date():
    records, _ = map_records(
        snapshot(
            order_lines=(contract_line(),),
            composite_orders=(contract_order(),),
            fiscal_years=(),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    contract = records[0]
    assert isinstance(contract, ContractData)
    group = contract.cost_data.invoice_groups[0]
    assert group.group_id == INVOICE_NUMBER
    assert group.invoices_period_from == INVOICE_DATE
    assert group.invoices_period_to == INVOICE_DATE
