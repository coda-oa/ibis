from config.data.models import PortalSettings


def get_portal_settings() -> PortalSettings | None:
    return PortalSettings.objects.filter(pk=1).first()


def save_portal_settings(
    *,
    home_institution_name: str,
    home_institution_name_type: str,
    home_institution_id_value: str,
    home_institution_id_type: str,
    home_currency: str,
) -> PortalSettings:
    settings, _ = PortalSettings.objects.update_or_create(
        pk=1,
        defaults={
            "home_institution_name": home_institution_name,
            "home_institution_name_type": home_institution_name_type,
            "home_institution_id_value": home_institution_id_value,
            "home_institution_id_type": home_institution_id_type,
            "home_currency": home_currency,
        },
    )
    return settings
