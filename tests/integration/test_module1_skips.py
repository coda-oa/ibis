from pathlib import Path

import pytest
from config.actions.folio_adapter import build_module1_xml
from config.actions.folio_sync import sync_module1
from config.data.models import Contract, Source
from django.apps import apps

from tests.integration.folio_api import FolioApi, unique
from tests.integration.folio_builders import (
    approve_and_pay_invoice,
    baseline_refs,
    create_invoice,
    create_invoice_line,
    create_ongoing_order,
    create_vendor,
)
from tests.integration.module1_sync import (
    create_portal_settings,
    sync_settings,
    write_mapping,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test__sync__untagged_ongoing_order__skips_contract_with_warnings(tmp_path: Path):
    api = FolioApi()
    try:
        refs = baseline_refs(api)
        vendor = create_vendor(api)
        title = unique("Untagged subscription")
        order = create_ongoing_order(
            api,
            refs,
            str(vendor["id"]),
            title=title,
            tags=(),
            price=75.0,
        )
        line_id = str(order["poLines"][0]["id"])
        invoice = create_invoice(
            api,
            str(vendor["id"]),
            str(refs.fiscal_year["id"]),
        )
        invoice_id = str(invoice["id"])
        create_invoice_line(
            api,
            invoice_id,
            line_id,
            refs.fund,
            amount=75.0,
            release_encumbrance=False,
        )
        approve_and_pay_invoice(api, invoice_id)

        mapping_path = write_mapping(
            tmp_path,
            material_type=str(refs.material_type["name"]),
        )
        settings = sync_settings(mapping_path, unique("unrepresentable"))
        create_portal_settings()

        summary = sync_module1(settings, builder=build_module1_xml)

        assert summary.status == "imported"
        source = Source.objects.get(name=settings.source_name)
        assert not Contract.objects.filter(
            import_record__source=source,
            contract_name=title,
        ).exists()
        assert any(
            f"line {line_id}: missing contract tag(s)" in warning for warning in summary.warnings
        )
        assert any(
            f"line {line_id}: unreleased encumbrance" in warning for warning in summary.warnings
        )
        assert not any(model.__name__ == "Reservation" for model in apps.get_models())
    finally:
        api.close()
