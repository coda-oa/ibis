from io import StringIO
from pathlib import Path

import pytest
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import SyncSummary
from config.actions.module1_import import ImportStatus
from config.data.models import Source
from django.core.management import call_command

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).parents[2] / "fixtures" / "opencost"
PUBLICATION_XML = (FIXTURES / "publication-book.xml").read_text(encoding="utf-8")


def test__command__prints_counts(monkeypatch, home_settings):
    captured: dict[str, str | None] = {}

    def fake_from_env(cls, source_name=None):
        captured["source_name"] = source_name
        return SyncSettings(
            folio_base_url="http://folio.test",
            folio_tenant="diku",
            folio_username="u",
            folio_password="p",
            source_name=source_name or "folio-diku",
        )

    def fake_build_module1_xml(settings):
        return PUBLICATION_XML.encode("utf-8"), ["mapper warning"]

    monkeypatch.setattr(SyncSettings, "from_env", classmethod(fake_from_env))
    monkeypatch.setattr(
        "config.interfaces.management_commands.management.commands.sync_module1.build_module1_xml",
        fake_build_module1_xml,
    )
    stdout = StringIO()

    call_command("sync_module1", "--source", "folio-diku", stdout=stdout)

    output = stdout.getvalue()
    assert captured["source_name"] == "folio-diku"
    assert "publications=1" in output
    assert "contracts=0" in output
    assert "warning: mapper warning" in output
    assert Source.objects.get(name="folio-diku").tenant == "diku"


def test__command__mapping_option__overrides_settings(monkeypatch, tmp_path):
    captured: dict[str, object] = {}

    def fake_from_env(cls, source_name=None):
        return SyncSettings(
            folio_base_url="http://folio.test",
            folio_tenant="diku",
            folio_username="u",
            folio_password="p",
            source_name=source_name or "folio-diku",
            mapping_path=Path("default-mapping.yaml"),
        )

    def fake_sync_module1(settings, *, builder):
        captured["settings"] = settings
        captured["builder"] = builder
        return SyncSummary(
            status=ImportStatus.IMPORTED,
            counts={"publications": 0, "contracts": 0},
            warnings=[],
        )

    monkeypatch.setattr(SyncSettings, "from_env", classmethod(fake_from_env))
    monkeypatch.setattr(
        "config.interfaces.management_commands.management.commands.sync_module1.sync_module1",
        fake_sync_module1,
    )
    mapping_path = tmp_path / "mapping.yaml"
    mapping_path.write_text("", encoding="utf-8")
    stdout = StringIO()

    call_command(
        "sync_module1",
        "--source",
        "folio-diku",
        "--mapping",
        str(mapping_path),
        stdout=stdout,
    )

    settings = captured["settings"]
    assert isinstance(settings, SyncSettings)
    assert settings.mapping_path == mapping_path
    assert captured["builder"] is not None
