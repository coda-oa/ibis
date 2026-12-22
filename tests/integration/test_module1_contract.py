from decimal import Decimal
from pathlib import Path

import pytest
from config.actions.folio_adapter import build_module1_xml
from config.actions.folio_sync import sync_module1
from config.data.models import (
    AmountPaid,
    ContractIdentifier,
    Invoice,
    InvoiceGroup,
    PublicationIdentifier,
    Source,
)
from scripts.seed_folio_baseline import FISCAL_YEAR_CODE

from tests.integration.folio_api import FolioApi, unique
from tests.integration.folio_builders import (
    approve_and_pay_invoice,
    baseline_refs,
    create_adjustment_preset,
    create_invoice,
    create_invoice_adjustment,
    create_invoice_line,
    create_one_time_order,
    create_ongoing_order,
    create_vendor,
)
from tests.integration.module1_sync import (
    create_portal_settings,
    sync_settings,
    write_mapping,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test__sync__tagged_ongoing_order__imports_contract(tmp_path: Path):
    api = FolioApi()
    try:
        refs = baseline_refs(api)
        vendor = create_vendor(api)
        contract_id = unique("opencostid")
        title = unique("Subscription")
        tags = (
            f"ibis:contract-id={contract_id}",
            "ibis:contract-id-type=opencostid",
            "ibis:contract-period-start=2026-01-01",
            "ibis:contract-period-end=2026-12-31",
        )
        order = create_ongoing_order(
            api,
            refs,
            str(vendor["id"]),
            title=title,
            tags=tags,
            price=1500.0,
        )
        line = order["poLines"][0]
        line_id = str(line["id"])
        invoice = create_invoice(
            api,
            str(vendor["id"]),
            str(refs.fiscal_year["id"]),
        )
        invoice_id = str(invoice["id"])
        create_invoice_line(api, invoice_id, line_id, refs.fund, amount=1500.0)
        approve_and_pay_invoice(api, invoice_id)

        mapping_path = write_mapping(
            tmp_path,
            material_type=str(refs.material_type["name"]),
        )
        settings = sync_settings(mapping_path, unique("contract"))
        create_portal_settings()

        summary = sync_module1(settings, builder=build_module1_xml)

        assert summary.status == "imported"
        assert summary.counts["contracts"] >= 1

        source = Source.objects.get(name=settings.source_name)
        identifier = ContractIdentifier.objects.get(
            type="opencostid",
            value=contract_id,
        )
        contract = identifier.contract
        assert contract.import_record.source == source
        assert contract.contract_name == title
        assert contract.participation_from == "2026-01-01"
        assert contract.participation_to == "2026-12-31"
        primary = ContractIdentifier.objects.get(contract=contract, role="primary")
        assert primary.value == contract_id
        assert primary.type == "opencostid"
        group = InvoiceGroup.objects.get(contract=contract)
        assert group.group_id == FISCAL_YEAR_CODE
        assert group.invoices_period_from == "2026-01-01"
        assert group.invoices_period_to == "2026-12-31"
        invoice_record = Invoice.objects.get(contract=contract, invoice_group=group)
        amount = AmountPaid.objects.get(invoice=invoice_record)
        assert amount.amount == Decimal("1500.0")
        assert amount.cost_type == "read"
        assert amount.vat is None
    finally:
        api.close()


def test__sync__vat_adjustment__separates_net_and_vat(tmp_path: Path):
    api = FolioApi()
    try:
        refs = baseline_refs(api)
        vendor = create_vendor(api)
        product_id = unique("978-3-11")
        order = create_one_time_order(
            api,
            refs,
            str(vendor["id"]),
            product_id=product_id,
            price=1000.0,
        )
        line_id = str(order["poLines"][0]["id"])
        preset = create_adjustment_preset(api)
        adjustment = create_invoice_adjustment(preset, refs.fund, amount=190.0)
        invoice = create_invoice(
            api,
            str(vendor["id"]),
            str(refs.fiscal_year["id"]),
            adjustments=(adjustment,),
        )
        invoice_id = str(invoice["id"])
        create_invoice_line(api, invoice_id, line_id, refs.fund, amount=1000.0)
        approve_and_pay_invoice(api, invoice_id)

        mapping_path = write_mapping(
            tmp_path,
            material_type=str(refs.material_type["name"]),
            vat_adjustment_ids=(str(preset["id"]),),
        )
        settings = sync_settings(mapping_path, unique("vat"))
        create_portal_settings()

        summary = sync_module1(settings, builder=build_module1_xml)

        assert summary.status == "imported"
        identifier = PublicationIdentifier.objects.get(
            type="isbn",
            value=product_id,
        )
        publication = identifier.publication
        amount = AmountPaid.objects.get(invoice__publication=publication)
        invoice_record = Invoice.objects.get(publication=publication)
        assert amount.amount == Decimal("1000.0")
        assert amount.vat == Decimal("190.0")
        assert invoice_record.amount_invoice == Decimal("1190.0")
    finally:
        api.close()
