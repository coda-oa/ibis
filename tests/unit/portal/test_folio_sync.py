from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import SyncInProgress, sync_module1
from config.actions.import_normalizer import SnapshotCounts
from config.actions.module1_import import ImportResult, ImportStatus
from config.data.models import Import, Publication, Source

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).parents[2] / "fixtures" / "opencost"
PUBLICATION_XML = (FIXTURES / "publication-book.xml").read_text(encoding="utf-8")
INVALID_XML = '<data xmlns="https://opencost.de"><publication /></data>'


class FakeBuilder:
    def __init__(self, raw_xml: str = "<data/>", warnings: tuple[str, ...] = ()):
        self.raw_xml = raw_xml
        self.warnings = warnings
        self.calls: list[SyncSettings] = []

    def __call__(self, settings: SyncSettings) -> tuple[bytes, list[str]]:
        self.calls.append(settings)
        return self.raw_xml.encode("utf-8"), list(self.warnings)


class FakeImporter:
    def __init__(self, result: ImportResult):
        self.result = result
        self.calls: list[tuple[str | bytes, Source]] = []

    def __call__(self, raw_xml: str | bytes, source: Source) -> ImportResult:
        self.calls.append((raw_xml, source))
        return self.result


class FakeLockFactory:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.entries: list[str] = []
        self.exits: list[str] = []

    @contextmanager
    def __call__(self, source_name: str) -> Generator[None]:
        self.entries.append(source_name)
        if self.fail:
            raise SyncInProgress(f"sync already in progress for source {source_name}")
        try:
            yield
        finally:
            self.exits.append(source_name)


def _settings(source_name: str = "folio-diku") -> SyncSettings:
    return SyncSettings(
        folio_base_url="http://folio.test",
        folio_tenant="diku",
        folio_username="u",
        folio_password="p",
        source_name=source_name,
        mapping_path=Path("config/ibis-mapping.yaml"),
        schema_path=Path("docs/xsd/opencost_ibis.xsd"),
    )


def test__sync__missing_source__is_created():
    settings = _settings("folio-new")
    builder = FakeBuilder()
    importer = FakeImporter(
        ImportResult(
            status=ImportStatus.IMPORTED,
            import_id=1,
            counts=SnapshotCounts(publications=1),
        )
    )
    lock = FakeLockFactory()

    summary = sync_module1(
        settings,
        builder=builder,
        importer=importer,
        lock_factory=lock,
    )

    source = Source.objects.get(name="folio-new")
    assert source.tenant == "diku"
    assert lock.entries == ["folio-new"]
    assert builder.calls == [settings]
    assert importer.calls == [(b"<data/>", source)]
    assert summary.status == ImportStatus.IMPORTED
    assert summary.counts["publications"] == 1


def test__sync__valid_xml__is_imported(home_settings):
    settings = _settings("folio-valid")
    builder = FakeBuilder(raw_xml=PUBLICATION_XML)
    lock = FakeLockFactory()

    summary = sync_module1(
        settings,
        builder=builder,
        lock_factory=lock,
    )

    source = Source.objects.get(name="folio-valid")
    assert summary.status == ImportStatus.IMPORTED
    assert summary.counts["publications"] == 1
    assert Publication.objects.filter(import_record__source=source).count() == 1
    assert Publication.objects.get(import_record__source=source).publication_type == "book"


def test__sync__invalid_xml__reports_invalid(home_settings):
    settings = _settings("folio-invalid")
    builder = FakeBuilder(raw_xml=INVALID_XML)
    lock = FakeLockFactory()

    summary = sync_module1(
        settings,
        builder=builder,
        lock_factory=lock,
    )

    source = Source.objects.get(name="folio-invalid")
    assert summary.status == ImportStatus.INVALID
    assert summary.counts["publications"] == 0
    assert summary.warnings
    assert Import.objects.filter(source=source).count() == 0


def test__source_lock__second_run_aborts():
    settings = _settings("folio-locked")
    builder = FakeBuilder()
    lock = FakeLockFactory(fail=True)

    with pytest.raises(SyncInProgress):
        sync_module1(settings, builder=builder, lock_factory=lock)

    assert builder.calls == []
    assert not Source.objects.filter(name=settings.source_name).exists()


def test__source_lock__release_on_exception():
    settings = _settings("folio-failing")
    lock = FakeLockFactory()

    class FailingBuilder:
        def __call__(self, settings: SyncSettings) -> tuple[bytes, list[str]]:
            raise RuntimeError("builder failed")

    with pytest.raises(RuntimeError, match="builder failed"):
        sync_module1(settings, builder=FailingBuilder(), lock_factory=lock)

    assert lock.entries == ["folio-failing"]
    assert lock.exits == ["folio-failing"]
