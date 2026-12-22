import os
from pathlib import Path

import yaml
from config.actions.folio_settings import SyncSettings
from config.data.models import PortalSettings


def write_mapping(
    tmp_path: Path,
    *,
    material_type: str,
    publication_type: str = "book",
    vat_adjustment_ids: tuple[str, ...] = (),
) -> Path:
    path = tmp_path / "mapping.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "publication_type": {
                    "material_type": {material_type: publication_type},
                },
                "vat": {"adjustment_ids": list(vat_adjustment_ids)},
            }
        ),
        encoding="utf-8",
    )
    return path


def sync_settings(mapping_path: Path, source_name: str) -> SyncSettings:
    return SyncSettings(
        folio_base_url=os.environ["FOLIO_TEST_BASE_URL"],
        folio_tenant=os.environ["FOLIO_TEST_TENANT"],
        folio_username=os.environ["FOLIO_TEST_USERNAME"],
        folio_password=os.environ["FOLIO_TEST_PASSWORD"],
        source_name=source_name,
        mapping_path=mapping_path,
    )


def create_portal_settings(
    home_institution_name: str = "TU Braunschweig",
    home_currency: str = "EUR",
) -> PortalSettings:
    return PortalSettings.objects.create(
        pk=1,
        home_institution_name=home_institution_name,
        home_currency=home_currency,
    )
