import os
from decimal import Decimal
from pathlib import Path

import pytest
import yaml
from config.actions.folio_adapter import build_module1_xml
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import sync_module1
from config.data.models import (
    AmountPaid,
    Invoice,
    PortalSettings,
    PublicationIdentifier,
    Source,
)

from tests.integration.folio_api import FolioApi, unique
from tests.integration.folio_builders import create_paid_publication

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def _mapping(tmp_path: Path, material_type: str) -> Path:
    path = tmp_path / "mapping.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "publication_type": {
                    "material_type": {material_type: "book"},
                },
                "vat": {"adjustment_ids": []},
            }
        ),
        encoding="utf-8",
    )
    return path


def _settings(mapping_path: Path, source_name: str) -> SyncSettings:
    return SyncSettings(
        folio_base_url=os.environ["FOLIO_TEST_BASE_URL"],
        folio_tenant=os.environ["FOLIO_TEST_TENANT"],
        folio_username=os.environ["FOLIO_TEST_USERNAME"],
        folio_password=os.environ["FOLIO_TEST_PASSWORD"],
        source_name=source_name,
        mapping_path=mapping_path,
    )


def test__sync__seeded_publication__imports_net_amount(tmp_path: Path):
    api = FolioApi()
    try:
        fixture = create_paid_publication(api)
        mapping_path = _mapping(tmp_path, fixture.material_type_name)
        settings = _settings(mapping_path, unique("publication"))
        PortalSettings.objects.create(
            pk=1,
            home_institution_name="TU Braunschweig",
            home_currency="EUR",
        )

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
