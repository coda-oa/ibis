from pathlib import Path

import pytest
from config.actions.module1_import import ImportStatus, import_module1_xml
from config.data.models import Contract, Import, Institution, Publication

from tests.unit.portal.builders import portal_settings, source

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).parents[2] / "fixtures" / "opencost"
PUBLICATION_XML = (FIXTURES / "publication-book.xml").read_text(encoding="utf-8")
CONTRACT_XML = (FIXTURES / "contract-journal.xml").read_text(encoding="utf-8")
INVALID_XML = '<data xmlns="https://opencost.de"><publication /></data>'


def test__import__invalid_xml__stores_nothing(home_settings):
    source_record = source()

    result = import_module1_xml(INVALID_XML, source_record)

    assert result.status == ImportStatus.INVALID
    assert result.errors
    assert Import.objects.count() == 0


def test__import__invalid_xml_after_valid__keeps_previous_active(home_settings):
    source_record = source()
    first = import_module1_xml(PUBLICATION_XML, source_record)

    result = import_module1_xml(INVALID_XML, source_record)

    assert result.status == ImportStatus.INVALID
    assert Import.objects.count() == 1
    assert Import.objects.get(source=source_record).pk == first.import_id
    assert Publication.objects.filter(import_record_id=first.import_id).exists()


def test__import__institution_mismatch__stores_nothing():
    portal_settings(home_institution_name="TU Braunschweig")
    source_record = source()

    result = import_module1_xml(PUBLICATION_XML, source_record)

    assert result.status == ImportStatus.INVALID
    assert any("institution" in error for error in result.errors)
    assert Import.objects.count() == 0


def test__import__same_hash__returns_unchanged(home_settings):
    source_record = source()
    first = import_module1_xml(PUBLICATION_XML, source_record)

    result = import_module1_xml(PUBLICATION_XML, source_record)

    assert result.status == ImportStatus.UNCHANGED
    assert result.import_id == first.import_id
    assert Import.objects.count() == 1
    assert Publication.objects.count() == 1


def test__import__replaces_only_same_source(home_settings):
    source_a = source("folio-a")
    source_b = source("folio-b")
    import_module1_xml(PUBLICATION_XML, source_a)
    other = import_module1_xml(CONTRACT_XML, source_b)

    result = import_module1_xml(CONTRACT_XML, source_a)

    assert result.status == ImportStatus.IMPORTED
    active_a = Import.objects.get(source=source_a, status=Import.Status.ACTIVE)
    replaced_a = Import.objects.get(source=source_a, status=Import.Status.REPLACED)
    assert active_a.pk == result.import_id
    assert Publication.objects.filter(import_record=replaced_a).count() == 0
    assert Contract.objects.filter(import_record=active_a).count() == 1
    assert Institution.objects.filter(import_record=replaced_a).count() == 0
    assert Import.objects.get(source=source_b).pk == other.import_id
    assert Contract.objects.filter(import_record_id=other.import_id).count() == 1
