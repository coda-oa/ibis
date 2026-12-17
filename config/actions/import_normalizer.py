from dataclasses import dataclass
from decimal import Decimal
from xml.etree import ElementTree as ET

from config.data import models

NS = "https://opencost.de"


@dataclass(frozen=True)
class SnapshotCounts:
    publications: int = 0
    contracts: int = 0
    institutions: int = 0
    invoices: int = 0
    invoice_groups: int = 0
    amounts_paid: int = 0


def _q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def _text(parent: ET.Element | None, tag: str) -> str:
    if parent is None:
        return ""
    node = parent.find(_q(tag))
    if node is None or node.text is None:
        return ""
    return node.text.strip()


def _decimal(parent: ET.Element | None, tag: str) -> Decimal | None:
    text = _text(parent, tag)
    return Decimal(text) if text else None


def _store_institution(record: models.Import, element: ET.Element) -> models.Institution:
    institution = element.find(_q("institution"))
    name = institution.find(_q("name")) if institution is not None else None
    identifier = institution.find(_q("id")) if institution is not None else None
    return models.Institution.objects.create(
        import_record=record,
        name=_text(name, "value"),
        name_type=_text(name, "type") or "full",
        id_value=_text(identifier, "value"),
        id_type=_text(identifier, "type"),
    )


def _publication_identifier(
    publication: models.Publication,
    role: str,
    value: str,
    identifier_type: str,
) -> None:
    models.PublicationIdentifier.objects.create(
        publication=publication,
        role=role,
        value=value,
        type=identifier_type,
    )


def _contract_identifier(
    contract: models.Contract,
    role: str,
    value: str,
    identifier_type: str,
) -> None:
    models.ContractIdentifier.objects.create(
        contract=contract,
        role=role,
        value=value,
        type=identifier_type,
    )


def _identifier_nodes(element: ET.Element, container_tag: str) -> list[ET.Element]:
    container = element.find(_q(container_tag))
    if container is None:
        return []
    return container.findall(_q("id"))


def _identifier_values(node: ET.Element) -> tuple[str, str]:
    return _text(node, "value"), _text(node, "type")


def _publication_primary_values(primary: ET.Element) -> tuple[str, str] | None:
    doi = _text(primary, "doi")
    if doi:
        return doi, "doi"
    identifier_node = primary.find(_q("id"))
    if identifier_node is not None:
        return _identifier_values(identifier_node)
    bibliographic = primary.find(_q("bibliographic_information"))
    if bibliographic is not None:
        return _text(bibliographic, "Title"), "bibliographic_information"
    return None


def _store_publication_identifier_nodes(
    publication: models.Publication,
    role: str,
    identifier_nodes: list[ET.Element],
) -> None:
    for identifier_node in identifier_nodes:
        value, identifier_type = _identifier_values(identifier_node)
        _publication_identifier(publication, role, value, identifier_type)


def _store_publication_primary_identifier(
    publication: models.Publication, element: ET.Element
) -> None:
    primary = element.find(_q("primary_identifier"))
    if primary is None:
        return
    values = _publication_primary_values(primary)
    if values is not None:
        _publication_identifier(publication, "primary", values[0], values[1])


def _store_publication_identifiers(publication: models.Publication, element: ET.Element) -> None:
    _store_publication_primary_identifier(publication, element)
    _store_publication_identifier_nodes(
        publication, "secondary", _identifier_nodes(element, "secondary_identifiers")
    )
    _store_publication_identifier_nodes(
        publication, "host_item", _identifier_nodes(element, "host_item")
    )


def _store_contract_primary_identifier(contract: models.Contract, element: ET.Element) -> None:
    primary = element.find(_q("primary_identifier"))
    if primary is None:
        return
    _contract_identifier(
        contract,
        "primary",
        _text(primary, "value"),
        _text(primary, "type"),
    )


def _store_contract_identifier_nodes(
    contract: models.Contract,
    role: str,
    identifier_nodes: list[ET.Element],
) -> None:
    for identifier_node in identifier_nodes:
        value, identifier_type = _identifier_values(identifier_node)
        _contract_identifier(contract, role, value, identifier_type)


def _store_contract_identifiers(contract: models.Contract, element: ET.Element) -> None:
    _store_contract_primary_identifier(contract, element)
    _store_contract_identifier_nodes(
        contract, "secondary", _identifier_nodes(element, "secondary_identifiers")
    )


def _store_amount_paid(invoice: models.Invoice, node: ET.Element) -> None:
    models.AmountPaid.objects.create(
        invoice=invoice,
        currency=_text(node, "currency"),
        amount=_decimal(node, "amount"),
        vat=_decimal(node, "vat"),
        cost_type=_text(node, "cost_type"),
        payment_status=_text(node, "payment_status"),
        payment_method=_text(node, "payment_method"),
        payment_model=_text(node, "payment_model"),
        original_currency=_text(node, "original_currency"),
        original_amount=_decimal(node, "original_amount"),
        gl_account=_text(node, "gl_account"),
        paying_unit=_text(node, "paying_unit"),
        cost_centre=_text(node, "cost_centre"),
        transfer_reference=_text(node, "transfer_reference"),
        comment=_text(node, "comment"),
        processing_date=_text(node, "processing_date"),
    )


def _store_invoice(
    record: models.Import,
    node: ET.Element,
    *,
    publication: models.Publication | None = None,
    contract: models.Contract | None = None,
    invoice_group: models.InvoiceGroup | None = None,
) -> tuple[models.Invoice, int]:
    amount_invoice = node.find(_q("amount_invoice"))
    amount_nodes = node.find(_q("amounts_paid"))
    amount_paid = amount_nodes.findall(_q("amount_paid")) if amount_nodes is not None else []
    currency = _text(amount_invoice, "currency")
    if not currency and amount_paid:
        currency = _text(amount_paid[0], "currency")
    dates = node.find(_q("dates"))
    invoice = models.Invoice.objects.create(
        import_record=record,
        publication=publication,
        contract=contract,
        invoice_group=invoice_group,
        invoice_number=_text(node, "invoice_number"),
        creditor=_text(node, "creditor"),
        currency=currency,
        invoice_date=_text(dates, "invoice"),
        paid_date=_text(dates, "paid"),
        amount_invoice=_decimal(amount_invoice, "amount"),
    )
    for amount_node in amount_paid:
        _store_amount_paid(invoice, amount_node)
    return invoice, len(amount_paid)


def _store_part_of_contract(publication: models.Publication, node: ET.Element) -> None:
    primary = node.find(_q("primary_identifier"))
    models.PartOfContract.objects.create(
        publication=publication,
        contract_primary_value=_text(primary, "value"),
        contract_primary_type=_text(primary, "type"),
        group_id=_text(node, "group_id"),
    )


def _store_publication_cost_data(
    record: models.Import,
    publication: models.Publication,
    element: ET.Element,
) -> tuple[int, int]:
    cost_data = element.find(_q("cost_data"))
    if cost_data is None:
        return 0, 0
    invoices = 0
    amounts = 0
    for invoice_node in cost_data.findall(_q("invoice")):
        _, amount_count = _store_invoice(record, invoice_node, publication=publication)
        invoices += 1
        amounts += amount_count
    part_of_contract = cost_data.find(_q("part_of_contract"))
    if part_of_contract is not None:
        _store_part_of_contract(publication, part_of_contract)
    return invoices, amounts


def _store_publication(
    record: models.Import, element: ET.Element, institution: models.Institution
) -> tuple[models.Publication, int, int]:
    external = _text(element, "external_costsplitting")
    publication = models.Publication.objects.create(
        import_record=record,
        institution=institution,
        publication_type=_text(element, "publication_type"),
        external_costsplitting=(external.lower() == "true") if external else None,
    )
    _store_publication_identifiers(publication, element)
    invoices, amounts = _store_publication_cost_data(record, publication, element)
    return publication, invoices, amounts


def _store_invoice_group(
    record: models.Import,
    contract: models.Contract,
    group_node: ET.Element,
) -> tuple[int, int]:
    period = group_node.find(_q("invoices_period"))
    group = models.InvoiceGroup.objects.create(
        contract=contract,
        group_id=_text(group_node, "group_id"),
        invoices_period_from=_text(period, "from"),
        invoices_period_to=_text(period, "to"),
    )
    invoices = 0
    amounts = 0
    for invoice_node in group_node.findall(_q("invoice")):
        _, amount_count = _store_invoice(
            record,
            invoice_node,
            contract=contract,
            invoice_group=group,
        )
        invoices += 1
        amounts += amount_count
    return invoices, amounts


def _store_contract_invoice_groups(
    record: models.Import,
    contract: models.Contract,
    element: ET.Element,
) -> tuple[int, int, int]:
    cost_data = element.find(_q("cost_data"))
    if cost_data is None:
        return 0, 0, 0
    groups = 0
    invoices = 0
    amounts = 0
    for group_node in cost_data.findall(_q("invoice_group")):
        invoice_count, amount_count = _store_invoice_group(record, contract, group_node)
        groups += 1
        invoices += invoice_count
        amounts += amount_count
    return groups, invoices, amounts


def _store_contract(
    record: models.Import, element: ET.Element, institution: models.Institution
) -> tuple[models.Contract, int, int, int]:
    participation = element.find(_q("participation"))
    contract = models.Contract.objects.create(
        import_record=record,
        institution=institution,
        contract_name=_text(element, "contract_name"),
        participation_from=_text(participation, "from"),
        participation_to=_text(participation, "to"),
    )
    _store_contract_identifiers(contract, element)
    groups, invoices, amounts = _store_contract_invoice_groups(record, contract, element)
    return contract, groups, invoices, amounts


def normalize(record: models.Import, root: ET.Element) -> SnapshotCounts:
    publications = 0
    contracts = 0
    institutions = 0
    invoices = 0
    invoice_groups = 0
    amounts_paid = 0

    for element in root:
        if element.tag == _q("publication"):
            institution = _store_institution(record, element)
            _, invoice_count, amount_count = _store_publication(record, element, institution)
            institutions += 1
            publications += 1
            invoices += invoice_count
            amounts_paid += amount_count
        elif element.tag == _q("contract"):
            institution = _store_institution(record, element)
            _, group_count, invoice_count, amount_count = _store_contract(
                record, element, institution
            )
            institutions += 1
            contracts += 1
            invoice_groups += group_count
            invoices += invoice_count
            amounts_paid += amount_count

    return SnapshotCounts(
        publications=publications,
        contracts=contracts,
        institutions=institutions,
        invoices=invoices,
        invoice_groups=invoice_groups,
        amounts_paid=amounts_paid,
    )
