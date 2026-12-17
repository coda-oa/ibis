import pytest
from config.data.models import (
    AmountPaid,
    Invoice,
    PortalSettings,
)
from django.db import IntegrityError

from tests.unit.portal.builders import (
    contract,
    contract_invoice,
    import_record,
    invoice_group,
    publication,
    publication_invoice,
    source,
)

pytestmark = pytest.mark.django_db


def test__portal_settings__singleton__rejects_second_row():
    PortalSettings.objects.create(
        home_institution_name="TU Braunschweig",
        home_currency="EUR",
    )

    with pytest.raises(IntegrityError):
        PortalSettings.objects.create(
            home_institution_name="Other Library",
            home_currency="EUR",
        )


def test__portal_settings__currency_must_be_uppercase():
    with pytest.raises(IntegrityError):
        PortalSettings.objects.create(
            home_institution_name="TU Braunschweig",
            home_currency="eur",
        )


def test__source__active_import_is_unique():
    record_source = source()
    import_record(record_source, "a")

    with pytest.raises(IntegrityError):
        import_record(record_source, "b")


def test__invoice__publication_owner__has_no_invoice_group():
    invoice = publication_invoice(publication(import_record()))

    assert invoice.contract is None
    assert invoice.invoice_group is None


def test__invoice__contract_owner__requires_invoice_group():
    contract_record = contract(import_record())
    group = invoice_group(contract_record)
    invoice = contract_invoice(contract_record, group)

    assert invoice.publication is None
    assert invoice.invoice_group == group


def test__invoice__mixed_owner__is_rejected():
    record = import_record()
    publication_record = publication(record)
    contract_record = contract(record)
    group = invoice_group(contract_record)

    with pytest.raises(IntegrityError):
        Invoice.objects.create(
            import_record=record,
            publication=publication_record,
            contract=contract_record,
            invoice_group=group,
            currency="EUR",
        )


def test__amount_paid__currency_must_be_uppercase():
    invoice = publication_invoice(publication(import_record()))

    with pytest.raises(IntegrityError):
        AmountPaid.objects.create(
            invoice=invoice,
            currency="eur",
            amount="10.00",
            cost_type="other",
        )
