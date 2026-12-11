from pathlib import Path

import xmlschema

ROOT = Path(__file__).parents[3]
PROFILE = ROOT / "docs" / "xsd" / "opencost_ibis.xsd"
FIXTURES = Path(__file__).parents[2] / "fixtures" / "opencost"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test__profile_schema__compiles():
    schema = xmlschema.XMLSchema(PROFILE)

    assert "data" in schema.elements


def test__profile_schema__accepts_exchange_document_without_internal_fields():
    xmlschema.XMLSchema(PROFILE).validate(_fixture("publication-book.xml"))


def test__profile_schema__accepts_internal_booking_fields():
    xmlschema.XMLSchema(PROFILE).validate(_fixture("publication-book-internal-fields.xml"))


def test__profile_schema__accepts_contract_booking_fields():
    xmlschema.XMLSchema(PROFILE).validate(_fixture("contract-journal.xml"))
