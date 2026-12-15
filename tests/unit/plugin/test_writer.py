from decimal import Decimal
from pathlib import Path

import pytest
import xmlschema
from ibis_folio.writer import XmlValidationError, write_xml
from ibis_opencost.model import (
    BibliographicInformation,
    Identifier,
    PartOfContract,
    PublicationCostData,
    PublicationData,
    PublicationInvoiceData,
    PublicationPrimaryIdentifier,
)
from ibis_opencost.vocab import ContractPrimaryIdType

from tests.unit.plugin.builders import (
    contract_with_invoice_group,
    publication_with_booking_fields,
)

ROOT = Path(__file__).parents[3]
XSD = ROOT / "docs" / "xsd" / "opencost_ibis.xsd"
EXAMPLE_BOOK_TITLE = "Example book"
EXAMPLE_PUBLISHER = "Example Press"
SERIES_NAME = "Series A"
ESAC_VALUE = "ESAC-EXAMPLE"
GROUP_ID = "FY2026"
INVALID_CURRENCY = "eur"


def test__write_xml__publication__validates_against_profile():
    raw = write_xml([publication_with_booking_fields()], XSD)

    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())


def test__write_xml__contract__validates_against_profile():
    raw = write_xml([contract_with_invoice_group()], XSD)

    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())


def test__write_xml__bibliographic_information__validates_against_profile():
    item = publication_with_booking_fields()
    item = PublicationData(
        institution=item.institution,
        publication_type=item.publication_type,
        primary_identifier=PublicationPrimaryIdentifier(
            bibliographic_information=BibliographicInformation(
                title=EXAMPLE_BOOK_TITLE,
                publisher=EXAMPLE_PUBLISHER,
                is_part_of=SERIES_NAME,
            )
        ),
        cost_data=item.cost_data,
    )

    raw = write_xml([item], XSD)

    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())


def test__write_xml__publication_part_of_contract__validates_against_profile():
    item = publication_with_booking_fields()
    linked = PublicationData(
        institution=item.institution,
        publication_type=item.publication_type,
        primary_identifier=item.primary_identifier,
        cost_data=PublicationCostData(
            invoices=item.cost_data.invoices,
            part_of_contract=PartOfContract(
                primary_identifier=Identifier(value=ESAC_VALUE, type=ContractPrimaryIdType.ESAC),
                group_id=GROUP_ID,
            ),
        ),
    )

    raw = write_xml([linked], XSD)

    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())


def test__write_xml__invalid_currency__raises():
    item = publication_with_booking_fields()
    invoice = item.cost_data.invoices[0]
    invalid_invoice = PublicationInvoiceData(
        currency=INVALID_CURRENCY,
        number=invoice.number,
        invoice_date=invoice.invoice_date,
        amount_invoice=Decimal("120.00"),
        amounts_paid=invoice.amounts_paid,
    )
    invalid = PublicationData(
        institution=item.institution,
        publication_type=item.publication_type,
        primary_identifier=item.primary_identifier,
        cost_data=PublicationCostData(invoices=(invalid_invoice,)),
    )

    with pytest.raises(XmlValidationError, match="currency"):
        write_xml([invalid], XSD)
