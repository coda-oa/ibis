import pytest
from config.data.models import PortalSettings
from django.urls import reverse

from tests.unit.portal.builders import portal_settings

pytestmark = pytest.mark.django_db


def _payload(**overrides: str) -> dict[str, str]:
    values = {
        "home_institution_name": "TU Braunschweig",
        "home_institution_name_type": "full",
        "home_institution_id_value": "https://ror.org/example",
        "home_institution_id_type": "ror",
        "home_currency": "eur",
    }
    values.update(overrides)
    return values


def test__portal_settings__empty__renders_form(client):
    response = client.get(reverse("portal-settings"))

    content = response.content.decode()
    assert response.status_code == 200
    assert response.context["form"] is not None
    assert response.context["nav_active"] == "settings"
    assert "Portal settings" in content
    assert PortalSettings.objects.count() == 0


def test__portal_settings__post__saves_singleton(client):
    response = client.post(reverse("portal-settings"), _payload())

    settings = PortalSettings.objects.get()
    assert response.status_code == 302
    assert response.url == "/settings/"
    assert settings.pk == 1
    assert settings.home_institution_name == "TU Braunschweig"
    assert settings.home_institution_name_type == "full"
    assert settings.home_institution_id_value == "https://ror.org/example"
    assert settings.home_institution_id_type == "ror"
    assert settings.home_currency == "EUR"


def test__portal_settings__post__updates_existing(client):
    existing = portal_settings(home_institution_name="Old Library")
    response = client.post(
        reverse("portal-settings"),
        _payload(home_institution_name="TU Braunschweig"),
    )

    settings = PortalSettings.objects.get()
    assert response.status_code == 302
    assert settings.pk == existing.pk
    assert settings.home_institution_name == "TU Braunschweig"
    assert PortalSettings.objects.count() == 1


def test__portal_settings__post__invalid_currency__rejects(client):
    response = client.post(reverse("portal-settings"), _payload(home_currency="EURO"))

    form = response.context["form"]
    assert response.status_code == 200
    assert "home_currency" in form.errors
    assert PortalSettings.objects.count() == 0


def test__portal_settings__post__id_pair__requires_both(client):
    response = client.post(
        reverse("portal-settings"),
        _payload(home_institution_id_value="https://ror.org/example", home_institution_id_type=""),
    )

    form = response.context["form"]
    assert response.status_code == 200
    assert "home_institution_id_type" in form.errors
    assert PortalSettings.objects.count() == 0


def test__portal_settings__navigation__links_page(client):
    response = client.get(reverse("portal-settings"))

    content = response.content.decode()
    assert response.context["nav_active"] == "settings"
    assert 'href="/settings/"' in content
    assert "Settings" in content
