from decimal import Decimal
from pathlib import Path

import pytest
from config.actions.folio_adapter import build_module1_xml
from config.actions.folio_sync import sync_module1
from config.data.models import (
    AmountPaid,
    Invoice,
    PublicationIdentifier,
    Source,
)

from tests.integration.folio_api import FolioApi, unique
from tests.integration.folio_builders import create_paid_publication
from tests.integration.module1_sync import (
    create_portal_settings,
    sync_settings,
    write_mapping,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test__sync__seeded_publication__imports_net_amount(tmp_path: Path):
    api = FolioApi()
    try:
        fixture = create_paid_publication(api)
        mapping_path = write_mapping(tmp_path, material_type=fixture.material_type_name)
        settings = sync_settings(mapping_path, unique("publication"))
        create_portal_settings()

        summary = sync_module1(settings, builder=build_module1_xml)

        assert summary.status == "imported"
        assert summary.counts["publications"] >= 1
        assert summary.counts["amounts_paid"] >= 1

        source = Source.objects.get(name=settings.source_name)
        identifier = PublicationIdentifier.objects.get(
            type="isbn",
            value=fixture.product_id,
        )
        publication = identifier.publication
        assert publication.import_record.source == source
        assert publication.publication_type == "book"
        primary = PublicationIdentifier.objects.get(
            publication=publication,
            role="primary",
        )
        assert primary.type == "isbn"
        amount = AmountPaid.objects.get(invoice__publication=publication)
        assert amount.amount == Decimal("10.0")
        assert amount.vat is None
        assert amount.cost_type == "other"
        assert Invoice.objects.filter(publication=publication).count() == 1
    finally:
        api.close()
