from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from config.actions.import_normalizer import SnapshotCounts, normalize
from config.data.models import (
    AmountPaid,
    Contract,
    ContractIdentifier,
    Institution,
    Invoice,
    InvoiceGroup,
    PartOfContract,
    Publication,
    PublicationIdentifier,
)

from tests.unit.portal.builders import import_record
from tests.unit.portal.fixture_values import (
    BOOKING_COMMENT,
    BOOKING_COST_CENTRE,
    BOOKING_GL_ACCOUNT,
    BOOKING_ORIGINAL_AMOUNT,
    BOOKING_ORIGINAL_CURRENCY,
    BOOKING_PAYING_UNIT,
    BOOKING_PAYMENT_METHOD,
    BOOKING_PAYMENT_MODEL,
    BOOKING_PAYMENT_STATUS,
    BOOKING_PROCESSING_DATE,
    BOOKING_TRANSFER_REFERENCE,
    CONTRACT_AMOUNT_NET,
    CONTRACT_COST_TYPE_READ,
    CONTRACT_ESAC_ID,
    CONTRACT_ESAC_ID_TYPE,
    CONTRACT_INVOICE_DATE,
    CONTRACT_INVOICE_GROUP_ID,
    CONTRACT_NAME,
    CONTRACT_PARTICIPATION_FROM,
    CONTRACT_PARTICIPATION_TO,
    CURRENCY_EUR,
    PUBLICATION_AMOUNT_NET,
    PUBLICATION_COST_TYPE,
    PUBLICATION_INVOICE_DATE,
    PUBLICATION_ISBN,
    PUBLICATION_ISBN_TYPE,
    PUBLICATION_TYPE_BOOK,
)

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).parents[2] / "fixtures" / "opencost"


def _root(name: str) -> ET.Element:
    return ET.fromstring((FIXTURES / name).read_text(encoding="utf-8"))


def test__normalize__publication__creates_identifiers_and_amounts():
    record = import_record()

    counts = normalize(record, _root("publication-book.xml"))

    publication = Publication.objects.get(import_record=record)
    identifier = PublicationIdentifier.objects.get(publication=publication, role="primary")
    invoice = Invoice.objects.get(publication=publication)
    amount = AmountPaid.objects.get(invoice=invoice)
    assert identifier.value == PUBLICATION_ISBN
    assert identifier.type == PUBLICATION_ISBN_TYPE
    assert publication.publication_type == PUBLICATION_TYPE_BOOK
    assert invoice.currency == CURRENCY_EUR
    assert invoice.invoice_date == PUBLICATION_INVOICE_DATE
    assert amount.currency == CURRENCY_EUR
    assert amount.amount == PUBLICATION_AMOUNT_NET
    assert amount.cost_type == PUBLICATION_COST_TYPE
    assert amount.vat is None
    assert counts.publications == 1
    assert counts.invoices == 1
    assert counts.amounts_paid == 1


def test__normalize__contract__creates_groups_and_amounts():
    record = import_record()

    counts = normalize(record, _root("contract-journal.xml"))

    contract = Contract.objects.get(import_record=record)
    identifier = ContractIdentifier.objects.get(contract=contract, role="primary")
    group = InvoiceGroup.objects.get(contract=contract)
    invoice = Invoice.objects.get(invoice_group=group)
    amount = AmountPaid.objects.get(invoice=invoice)
    assert contract.contract_name == CONTRACT_NAME
    assert contract.participation_from == CONTRACT_PARTICIPATION_FROM
    assert contract.participation_to == CONTRACT_PARTICIPATION_TO
    assert identifier.value == CONTRACT_ESAC_ID
    assert identifier.type == CONTRACT_ESAC_ID_TYPE
    assert group.group_id == CONTRACT_INVOICE_GROUP_ID
    assert group.invoices_period_from == CONTRACT_PARTICIPATION_FROM
    assert group.invoices_period_to == CONTRACT_PARTICIPATION_TO
    assert invoice.invoice_date == CONTRACT_INVOICE_DATE
    assert amount.currency == CURRENCY_EUR
    assert amount.amount == CONTRACT_AMOUNT_NET
    assert amount.cost_type == CONTRACT_COST_TYPE_READ
    assert counts.contracts == 1
    assert counts.invoice_groups == 1
    assert counts.invoices == 1
    assert counts.amounts_paid == 1


def test__normalize__part_of_contract__is_linked():
    record = import_record()

    normalize(record, _root("publication-with-part-of-contract.xml"))

    publication = Publication.objects.get(import_record=record)
    link = PartOfContract.objects.get(publication=publication)
    assert link.contract_primary_value == CONTRACT_ESAC_ID
    assert link.contract_primary_type == CONTRACT_ESAC_ID_TYPE
    assert link.group_id == CONTRACT_INVOICE_GROUP_ID


def test__normalize__counts__match_document():
    record = import_record()

    counts = normalize(record, _root("module1-snapshot.xml"))

    assert counts.publications == Publication.objects.filter(import_record=record).count()
    assert counts.contracts == Contract.objects.filter(import_record=record).count()
    assert counts.institutions == Institution.objects.filter(import_record=record).count()
    assert counts.invoices == Invoice.objects.filter(import_record=record).count()
    assert (
        counts.invoice_groups == InvoiceGroup.objects.filter(contract__import_record=record).count()
    )
    assert counts.amounts_paid == AmountPaid.objects.filter(invoice__import_record=record).count()
    assert counts == SnapshotCounts(
        publications=1,
        contracts=1,
        institutions=2,
        invoices=2,
        invoice_groups=1,
        amounts_paid=2,
    )


def test__normalize__internal_booking_fields__are_stored():
    record = import_record()

    normalize(record, _root("publication-book-internal-fields.xml"))

    publication = Publication.objects.get(import_record=record)
    invoice = Invoice.objects.get(publication=publication)
    amount = AmountPaid.objects.get(invoice=invoice)
    assert amount.payment_status == BOOKING_PAYMENT_STATUS
    assert amount.payment_method == BOOKING_PAYMENT_METHOD
    assert amount.payment_model == BOOKING_PAYMENT_MODEL
    assert amount.original_currency == BOOKING_ORIGINAL_CURRENCY
    assert amount.original_amount == BOOKING_ORIGINAL_AMOUNT
    assert amount.gl_account == BOOKING_GL_ACCOUNT
    assert amount.paying_unit == BOOKING_PAYING_UNIT
    assert amount.cost_centre == BOOKING_COST_CENTRE
    assert amount.transfer_reference == BOOKING_TRANSFER_REFERENCE
    assert amount.comment == BOOKING_COMMENT
    assert amount.processing_date == BOOKING_PROCESSING_DATE
    assert (
        PublicationIdentifier.objects.filter(publication=publication, role="primary").count() == 1
    )
    assert ContractIdentifier.objects.count() == 0
    assert PublicationIdentifier.objects.count() == 1
