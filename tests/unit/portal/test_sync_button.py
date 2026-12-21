import pytest
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import SyncInProgress, SyncSummary
from config.actions.module1_import import ImportStatus
from django.urls import reverse

from tests.unit.portal.builders import source

pytestmark = pytest.mark.django_db


def _settings(source_name: str) -> SyncSettings:
    return SyncSettings(
        folio_base_url="http://folio.test",
        folio_tenant="diku",
        folio_username="u",
        folio_password="p",
        source_name=source_name,
    )


def _summary() -> SyncSummary:
    return SyncSummary(
        status=ImportStatus.IMPORTED,
        counts={"publications": 1, "contracts": 0},
        warnings=[],
    )


def test__sync_button__form__posts_source_pk(client):
    source_record = source("folio-diku")

    response = client.get(reverse("module-1"))

    content = response.content.decode()
    assert response.status_code == 200
    assert 'action="/module-1/sync/"' in content
    assert f'name="source_id" value="{source_record.pk}"' in content
    assert "Sync folio-diku" in content


def test__sync_button__success__redirects_with_counts(client, monkeypatch):
    source_record = source("folio-diku")
    captured: dict[str, object] = {}

    def fake_from_env(source_name=None):
        captured["source_name"] = source_name
        return _settings(source_name or "folio-diku")

    def fake_sync(settings, *, builder):
        captured["settings"] = settings
        captured["builder"] = builder
        return _summary()

    monkeypatch.setattr(SyncSettings, "from_env", staticmethod(fake_from_env))
    monkeypatch.setattr(
        "config.interfaces.http.views.sync_module1",
        fake_sync,
    )
    response = client.post(
        reverse("module-1-sync"),
        {"source_id": source_record.pk},
    )

    assert response.status_code == 302
    assert response.url == reverse("module-1")
    assert captured["source_name"] == "folio-diku"
    dashboard = client.get(reverse("module-1")).content.decode()
    assert "Synchronized folio-diku" in dashboard
    assert "publications=1" in dashboard
    assert "contracts=0" in dashboard


def test__sync_button__in_progress__adds_error_message(client, monkeypatch):
    source_record = source("folio-diku")

    def fake_from_env(source_name=None):
        return _settings(source_name or "folio-diku")

    def fake_sync(settings, *, builder):
        raise SyncInProgress("already running")

    monkeypatch.setattr(SyncSettings, "from_env", staticmethod(fake_from_env))
    monkeypatch.setattr(
        "config.interfaces.http.views.sync_module1",
        fake_sync,
    )
    response = client.post(
        reverse("module-1-sync"),
        {"source_id": source_record.pk},
    )

    assert response.status_code == 302
    assert response.url == reverse("module-1")
    dashboard = client.get(reverse("module-1")).content.decode()
    assert "Sync already in progress for folio-diku" in dashboard


def test__sync_button__generic_error__adds_error_message(client, monkeypatch):
    source_record = source("folio-diku")

    def fake_from_env(source_name=None):
        return _settings(source_name or "folio-diku")

    def fake_sync(settings, *, builder):
        raise RuntimeError("boom")

    monkeypatch.setattr(SyncSettings, "from_env", staticmethod(fake_from_env))
    monkeypatch.setattr(
        "config.interfaces.http.views.sync_module1",
        fake_sync,
    )
    response = client.post(
        reverse("module-1-sync"),
        {"source_id": source_record.pk},
    )

    assert response.status_code == 302
    assert response.url == reverse("module-1")
    dashboard = client.get(reverse("module-1")).content.decode()
    assert "Sync failed for folio-diku: boom" in dashboard
