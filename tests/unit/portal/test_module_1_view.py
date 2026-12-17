from decimal import Decimal

import pytest
from config.data.models import Import
from config.readers.module_1 import (
    CategoryTotal,
    CurrencyTotal,
    module_1_report,
)
from django.urls import reverse

from tests.unit.portal.builders import (
    amount_paid,
    contract,
    contract_invoice,
    import_record,
    invoice_group,
    publication,
    publication_invoice,
    source,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def module1_data() -> None:
    source_a = source("folio-a")
    import_a = import_record(source_a, "a")
    publication_a = publication(import_a)
    invoice_a = publication_invoice(publication_a)
    amount_paid(
        invoice_a,
        amount=Decimal("100.00"),
        vat=Decimal("19.00"),
    )

    source_b = source("folio-b")
    import_b = import_record(source_b, "b")
    contract_b = contract(import_b)
    group_b = invoice_group(contract_b)
    invoice_b = contract_invoice(contract_b, group_b)
    amount_paid(
        invoice_b,
        amount=Decimal("200.00"),
        vat=Decimal("10.00"),
        cost_type="read",
    )

    source_c = source("folio-c")
    import_c = import_record(source_c, "c")
    import_c.status = Import.Status.REPLACED
    import_c.save(update_fields=["status"])
    publication_c = publication(import_c)
    invoice_c = publication_invoice(publication_c)
    amount_paid(
        invoice_c,
        amount=Decimal("999.00"),
        cost_type="read",
    )


def test__module_1_report__counts_active_entities(module1_data):
    report = module_1_report()

    assert report.publication_count == 1
    assert report.contract_count == 1


def test__module_1_report__sums_paid_and_vat_by_currency(module1_data):
    report = module_1_report()

    assert report.currency_totals == (
        CurrencyTotal(
            currency="EUR",
            paid=Decimal("300.00"),
            vat=Decimal("29.00"),
        ),
    )


def test__module_1_report__breaks_down_publication_type(module1_data):
    report = module_1_report()

    assert report.publication_types == (
        CategoryTotal(label="book", currency="EUR", paid=Decimal("100.00")),
    )


def test__module_1_report__breaks_down_contract_cost_type(module1_data):
    report = module_1_report()

    assert report.contract_cost_types == (
        CategoryTotal(label="read", currency="EUR", paid=Decimal("200.00")),
    )


def test__module_1_report__lists_active_sources(module1_data):
    report = module_1_report()

    assert tuple(run.name for run in report.active_sources) == (
        "folio-a",
        "folio-b",
    )
    assert all(run.uploaded_at is not None for run in report.active_sources)


def test__module_1_report__excludes_replaced_imports(module1_data):
    report = module_1_report()

    assert report.currency_totals[0].paid == Decimal("300.00")


def test__module_1_view__renders_report(client, module1_data):
    response = client.get(reverse("module-1"))

    content = response.content.decode()
    assert response.status_code == 200
    assert "EUR" in content
    assert "300.00" in content
    assert "29.00" in content
    assert "book" in content
    assert "read" in content
    assert "folio-a" in content
    assert "folio-b" in content
    assert "999.00" not in content
