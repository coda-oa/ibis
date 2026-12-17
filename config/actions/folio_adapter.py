from ibis_folio.config import FolioConfig
from ibis_folio.pipeline import build_module1_xml as build_plugin_xml
from ibis_opencost.model import Institution
from ibis_opencost.vocab import InstitutionIdType, InstitutionNameType

from config.data import models

from .folio_settings import SyncSettings


def _institution(settings: models.PortalSettings) -> Institution:
    id_value = settings.home_institution_id_value or None
    id_type = (
        InstitutionIdType(settings.home_institution_id_type)
        if settings.home_institution_id_type
        else None
    )
    return Institution(
        name=settings.home_institution_name,
        name_type=InstitutionNameType(settings.home_institution_name_type or "full"),
        id_value=id_value,
        id_type=id_type,
    )


def build_module1_xml(settings: SyncSettings) -> tuple[bytes, list[str]]:
    portal_settings = models.PortalSettings.objects.first()
    if portal_settings is None:
        raise ValueError("portal settings are not configured")

    config = FolioConfig(
        base_url=settings.folio_base_url,
        tenant=settings.folio_tenant,
        username=settings.folio_username,
        password=settings.folio_password,
    )
    return build_plugin_xml(
        config,
        schema_path=settings.schema_path,
        mapping_path=settings.mapping_path,
        institution=_institution(portal_settings),
    )
