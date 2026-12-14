from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

import xmlschema
from ibis_opencost.model import (
    ContractAmountPaid,
    ContractData,
    ContractInvoiceData,
    ContractInvoiceGroup,
    Identifier,
    Institution,
    PartOfContract,
    PublicationAmountPaid,
    PublicationData,
    PublicationInvoiceData,
    PublicationPrimaryIdentifier,
)

NS = "https://opencost.de"
ET.register_namespace("", NS)

type XmlRecord = PublicationData | ContractData
type AmountPaid = PublicationAmountPaid | ContractAmountPaid


class XmlValidationError(ValueError):
    pass


def _q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def _text(parent: ET.Element, tag: str, value: object) -> ET.Element:
    child = ET.SubElement(parent, _q(tag))
    child.text = str(value)
    return child


def _decimal(value: Decimal) -> str:
    return format(value, "f")


def _append_identifier(parent: ET.Element, tag: str, identifier: Identifier) -> ET.Element:
    node = ET.SubElement(parent, _q(tag))
    _text(node, "value", identifier.value)
    _text(node, "type", identifier.type)
    return node


def _append_institution(parent: ET.Element, institution: Institution) -> None:
    node = ET.SubElement(parent, _q("institution"))
    name = ET.SubElement(node, _q("name"))
    _text(name, "value", institution.name)
    _text(name, "type", institution.name_type)
    if institution.id_value is not None and institution.id_type is not None:
        identifier = ET.SubElement(node, _q("id"))
        _text(identifier, "value", institution.id_value)
        _text(identifier, "type", institution.id_type)


def _append_publication_primary_identifier(
    parent: ET.Element, primary_identifier: PublicationPrimaryIdentifier
) -> None:
    node = ET.SubElement(parent, _q("primary_identifier"))
    if primary_identifier.doi is not None:
        _text(node, "doi", primary_identifier.doi)
    elif primary_identifier.id is not None:
        _append_identifier(node, "id", primary_identifier.id)
    elif primary_identifier.bibliographic_information is not None:
        information = primary_identifier.bibliographic_information
        bibliographic = ET.SubElement(node, _q("bibliographic_information"))
        _text(bibliographic, "Title", information.title)
        _text(bibliographic, "Publisher", information.publisher)
        if information.is_part_of is not None:
            _text(bibliographic, "isPartOf", information.is_part_of)


def _append_secondary_identifiers(parent: ET.Element, identifiers: tuple[Identifier, ...]) -> None:
    if not identifiers:
        return
    node = ET.SubElement(parent, _q("secondary_identifiers"))
    for identifier in identifiers:
        _append_identifier(node, "id", identifier)


def _append_host_item(parent: ET.Element, identifiers: tuple[Identifier, ...]) -> None:
    if not identifiers:
        return
    node = ET.SubElement(parent, _q("host_item"))
    for identifier in identifiers:
        _append_identifier(node, "id", identifier)


def _append_dates(parent: ET.Element, invoice_date: str | None, paid_date: str | None) -> None:
    dates = ET.SubElement(parent, _q("dates"))
    if invoice_date is not None:
        _text(dates, "invoice", invoice_date)
    if paid_date is not None:
        _text(dates, "paid", paid_date)


def _append_amount_paid(parent: ET.Element, amount: AmountPaid) -> None:
    node = ET.SubElement(parent, _q("amount_paid"))
    _text(node, "currency", amount.currency)
    _text(node, "amount", _decimal(amount.amount))
    _text(node, "cost_type", amount.cost_type)
    optional_fields = (
        ("vat", amount.vat),
        ("payment_status", amount.payment_status),
        ("payment_method", amount.payment_method),
        ("payment_model", amount.payment_model),
        ("original_currency", amount.original_currency),
        ("original_amount", amount.original_amount),
        ("gl_account", amount.gl_account),
        ("paying_unit", amount.paying_unit),
        ("cost_centre", amount.cost_centre),
        ("transfer_reference", amount.transfer_reference),
        ("comment", amount.comment),
        ("processing_date", amount.processing_date),
    )
    for tag, value in optional_fields:
        if value is None:
            continue
        if isinstance(value, Decimal):
            _text(node, tag, _decimal(value))
        else:
            _text(node, tag, value)


def _append_invoice(
    parent: ET.Element,
    invoice: PublicationInvoiceData | ContractInvoiceData,
) -> None:
    node = ET.SubElement(parent, _q("invoice"))
    if invoice.amount_invoice is not None:
        amount_invoice = ET.SubElement(node, _q("amount_invoice"))
        _text(amount_invoice, "currency", invoice.currency)
        _text(amount_invoice, "amount", _decimal(invoice.amount_invoice))
    if invoice.number is not None:
        _text(node, "invoice_number", invoice.number)
    if invoice.creditor is not None:
        _text(node, "creditor", invoice.creditor)
    _append_dates(node, invoice.invoice_date, invoice.paid_date)
    amounts_paid = ET.SubElement(node, _q("amounts_paid"))
    for amount in invoice.amounts_paid:
        _append_amount_paid(amounts_paid, amount)


def _append_part_of_contract(parent: ET.Element, part_of_contract: PartOfContract) -> None:
    node = ET.SubElement(parent, _q("part_of_contract"))
    if part_of_contract.group_id is not None:
        _text(node, "group_id", part_of_contract.group_id)
    primary = ET.SubElement(node, _q("primary_identifier"))
    _text(primary, "value", part_of_contract.primary_identifier.value)
    _text(primary, "type", part_of_contract.primary_identifier.type)


def _append_publication(root: ET.Element, publication: PublicationData) -> None:
    node = ET.SubElement(root, _q("publication"))
    _append_publication_primary_identifier(node, publication.primary_identifier)
    _append_secondary_identifiers(node, publication.secondary_identifiers)
    _append_host_item(node, publication.host_item_identifiers)
    _append_institution(node, publication.institution)
    _text(node, "publication_type", publication.publication_type)
    if publication.external_costsplitting is not None:
        _text(
            node,
            "external_costsplitting",
            str(publication.external_costsplitting).lower(),
        )

    cost_data = ET.SubElement(node, _q("cost_data"))
    for invoice in publication.cost_data.invoices:
        _append_invoice(cost_data, invoice)
    if publication.cost_data.part_of_contract is not None:
        _append_part_of_contract(cost_data, publication.cost_data.part_of_contract)


def _append_contract_invoice_group(parent: ET.Element, group: ContractInvoiceGroup) -> None:
    node = ET.SubElement(parent, _q("invoice_group"))
    _text(node, "group_id", group.group_id)
    period = ET.SubElement(node, _q("invoices_period"))
    _text(period, "from", group.invoices_period_from)
    _text(period, "to", group.invoices_period_to)
    for invoice in group.invoices:
        _append_invoice(node, invoice)


def _append_contract(root: ET.Element, contract: ContractData) -> None:
    node = ET.SubElement(root, _q("contract"))
    _text(node, "contract_name", contract.contract_name)
    _append_institution(node, contract.institution)
    participation = ET.SubElement(node, _q("participation"))
    _text(participation, "from", contract.participation_from)
    _text(participation, "to", contract.participation_to)
    primary = ET.SubElement(node, _q("primary_identifier"))
    _text(primary, "value", contract.primary_identifier.value)
    _text(primary, "type", contract.primary_identifier.type)
    _append_secondary_identifiers(node, contract.secondary_identifiers)

    cost_data = ET.SubElement(node, _q("cost_data"))
    for invoice_group in contract.cost_data.invoice_groups:
        _append_contract_invoice_group(cost_data, invoice_group)


def write_xml(records: Sequence[XmlRecord], schema_path: Path) -> bytes:
    root = ET.Element(_q("data"))
    for record in records:
        if isinstance(record, PublicationData):
            _append_publication(root, record)
        elif isinstance(record, ContractData):
            _append_contract(root, record)
        else:
            raise TypeError(f"unsupported XML record: {type(record).__name__}")

    raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    schema = xmlschema.XMLSchema(str(schema_path))
    errors = [str(error) for error in schema.iter_errors(raw.decode("utf-8"))]
    if errors:
        raise XmlValidationError("; ".join(errors[:5]))
    return raw
