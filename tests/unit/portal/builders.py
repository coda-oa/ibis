from decimal import Decimal

from config.data.models import (
    AmountPaid,
    Contract,
    Import,
    Institution,
    Invoice,
    InvoiceGroup,
    PortalSettings,
    Publication,
    Source,
)


def source(name: str = "folio-diku") -> Source:
    return Source.objects.create(name=name)


def portal_settings(
    home_institution_name: str = "Example Library",
    home_currency: str = "EUR",
) -> PortalSettings:
    return PortalSettings.objects.create(
        pk=1,
        home_institution_name=home_institution_name,
        home_currency=home_currency,
    )


def import_record(source_record: Source | None = None, content_hash: str = "a") -> Import:
    return Import.objects.create(
        source=source_record or source(),
        raw_xml="<data/>",
        content_hash=content_hash,
    )


def institution(import_record: Import) -> Institution:
    return Institution.objects.create(
        import_record=import_record,
        name="Example Library",
        name_type="full",
    )


def publication(import_record: Import) -> Publication:
    return Publication.objects.create(
        import_record=import_record,
        institution=institution(import_record),
        publication_type="book",
    )


def contract(import_record: Import) -> Contract:
    return Contract.objects.create(
        import_record=import_record,
        institution=institution(import_record),
        contract_name="Example subscription",
        participation_from="2026-01-01",
        participation_to="2026-12-31",
    )


def invoice_group(contract: Contract) -> InvoiceGroup:
    return InvoiceGroup.objects.create(
        contract=contract,
        group_id="FY2026",
        invoices_period_from="2026-01-01",
        invoices_period_to="2026-12-31",
    )


def publication_invoice(publication: Publication) -> Invoice:
    return Invoice.objects.create(
        import_record=publication.import_record,
        publication=publication,
        currency="EUR",
    )


def contract_invoice(contract: Contract, group: InvoiceGroup) -> Invoice:
    return Invoice.objects.create(
        import_record=contract.import_record,
        contract=contract,
        invoice_group=group,
        currency="EUR",
    )


def amount_paid(
    invoice: Invoice,
    *,
    currency: str = "EUR",
    amount: Decimal = Decimal("10.00"),
    vat: Decimal | None = None,
    cost_type: str = "other",
) -> AmountPaid:
    return AmountPaid.objects.create(
        invoice=invoice,
        currency=currency,
        amount=amount,
        vat=vat,
        cost_type=cost_type,
    )
