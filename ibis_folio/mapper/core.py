from dataclasses import dataclass
from datetime import date

from ibis_opencost.model import (
    BibliographicInformation,
    ContractData,
    Identifier,
    Institution,
    PublicationData,
    PublicationPrimaryIdentifier,
)
from ibis_opencost.vocab import (
    ContractPrimaryIdType,
    PublicationPrimaryIdType,
    PublicationSecondaryIdType,
)

from ibis_folio.client import JsonObject
from ibis_folio.mapping import MappingConfig
from ibis_folio.snapshot import FolioSnapshot

from . import classification, periods
from .helpers import iso_date, normalize_type, tag_value
from .index import SnapshotIndex, build_index

PUBLICATION_PRIMARY_TYPES = {item.value for item in PublicationPrimaryIdType}
PUBLICATION_SECONDARY_TYPES = {item.value for item in PublicationSecondaryIdType}


@dataclass(frozen=True)
class PoLineCandidate:
    line: JsonObject
    order: JsonObject
    instance: JsonObject
    paid: list[periods.PaidLine]


def _add_warning(warnings: list[str], message: str) -> None:
    if message not in warnings:
        warnings.append(message)


def _encumbrance_warnings(snapshot: FolioSnapshot) -> list[str]:
    warnings: list[str] = []
    for transaction in snapshot.encumbrances:
        encumbrance = transaction.get("encumbrance")
        if not isinstance(encumbrance, dict):
            continue
        line_id = encumbrance.get("sourcePoLineId")
        status = encumbrance.get("status")
        if status == "Unreleased":
            message = f"line {line_id}: unreleased encumbrance is not representable; skipped"
            _add_warning(warnings, message)
        elif status is None:
            _add_warning(warnings, f"line {line_id}: encumbrance status is missing")
    return warnings


def _title(line: JsonObject, instance: JsonObject) -> str:
    for value in (line.get("titleOrPackage"), instance.get("title")):
        if isinstance(value, str) and value.strip():
            return value.strip()
    number = line.get("poLineNumber")
    return f"Untitled ({number or '?'})"


def _publisher(order: JsonObject | None, index: SnapshotIndex) -> str | None:
    if order is None:
        return None
    return index.organizations.get(str(order.get("vendor") or ""))


def _raw_identifiers(
    line: JsonObject,
    instance: JsonObject,
    index: SnapshotIndex,
) -> list[tuple[str, str]]:
    type_map = index.identifier_types
    result: list[tuple[str, str]] = []
    details = line.get("details")
    product_ids = details.get("productIds") if isinstance(details, dict) else None
    if isinstance(product_ids, list):
        for item in product_ids:
            if not isinstance(item, dict):
                continue
            value = item.get("productId")
            raw_type = item.get("productIdType")
            if not isinstance(value, str) or not value.strip():
                continue
            identifier_type = type_map.get(str(raw_type), normalize_type(raw_type))
            result.append((value.strip(), identifier_type))
    instance_identifiers = instance.get("identifiers")
    if isinstance(instance_identifiers, list):
        for item in instance_identifiers:
            if not isinstance(item, dict):
                continue
            value = item.get("value")
            raw_type = item.get("type")
            if not isinstance(value, str) or not value.strip():
                continue
            identifier_type = type_map.get(str(raw_type), normalize_type(raw_type))
            result.append((value.strip(), identifier_type))
    hrid = instance.get("hrid")
    if isinstance(hrid, str) and hrid.strip():
        result.append((hrid.strip(), "local"))
    return result


def _dedupe_identifiers(
    identifiers: list[tuple[str, str]],
) -> list[tuple[str, str]]:
    seen: set[tuple[str, str]] = set()
    result: list[tuple[str, str]] = []
    for identifier in identifiers:
        if identifier in seen:
            continue
        seen.add(identifier)
        result.append(identifier)
    return result


def _first_identifier(
    identifiers: list[tuple[str, str]], accepted_types: set[str]
) -> tuple[str, str] | None:
    return next(
        (identifier for identifier in identifiers if identifier[1] in accepted_types),
        None,
    )


def _choose_primary_identifier(
    identifiers: list[tuple[str, str]],
) -> tuple[str, str] | None:
    for identifier_type in ("doi", "isbn"):
        match = _first_identifier(identifiers, {identifier_type})
        if match is not None:
            return match
    return _first_identifier(identifiers, PUBLICATION_PRIMARY_TYPES)


def _primary_identifier(
    identifier: tuple[str, str],
) -> PublicationPrimaryIdentifier:
    value, identifier_type = identifier
    if identifier_type == "doi":
        return PublicationPrimaryIdentifier(doi=value)
    return PublicationPrimaryIdentifier(id=Identifier(value=value, type=identifier_type))


def _bibliographic_primary_identifier(
    title: str,
    order: JsonObject | None,
    index: SnapshotIndex,
) -> PublicationPrimaryIdentifier | None:
    publisher = _publisher(order, index)
    if publisher is None:
        return None
    return PublicationPrimaryIdentifier(
        bibliographic_information=BibliographicInformation(title=title, publisher=publisher)
    )


def _secondary_identifiers(
    identifiers: list[tuple[str, str]],
    primary_key: tuple[str, str] | None,
) -> tuple[Identifier, ...]:
    return tuple(
        Identifier(value=value, type=identifier_type)
        for value, identifier_type in identifiers
        if (value, identifier_type) != primary_key
        if identifier_type in PUBLICATION_SECONDARY_TYPES
    )


def _publication_identity(
    line: JsonObject,
    order: JsonObject | None,
    instance: JsonObject,
    index: SnapshotIndex,
) -> tuple[PublicationPrimaryIdentifier, tuple[Identifier, ...], str] | None:
    identifiers = _dedupe_identifiers(_raw_identifiers(line, instance, index))
    primary_key = _choose_primary_identifier(identifiers)
    title = _title(line, instance)
    primary = (
        _primary_identifier(primary_key)
        if primary_key is not None
        else _bibliographic_primary_identifier(title, order, index)
    )
    if primary is None:
        return None
    return (
        primary,
        _secondary_identifiers(identifiers, primary_key),
        title,
    )


@dataclass(frozen=True)
class _ContractTags:
    contract_id: str
    id_type: str
    period_end: str
    period_start: str | None


def _read_contract_tags(
    line: JsonObject, order: JsonObject
) -> tuple[_ContractTags | None, list[str]]:
    contract_id = tag_value(line, order, "contract-id")
    contract_id_type = tag_value(line, order, "contract-id-type")
    period_end = tag_value(line, order, "contract-period-end")
    period_start = tag_value(line, order, "contract-period-start")

    missing = [
        key
        for key, value in (
            ("contract-id", contract_id),
            ("contract-id-type", contract_id_type),
            ("contract-period-end", period_end),
        )
        if value is None
    ]
    if missing:
        return None, [f"line {line.get('id')}: missing contract tag(s): {', '.join(missing)}"]
    assert contract_id is not None
    assert contract_id_type is not None
    assert period_end is not None
    return (
        _ContractTags(
            contract_id=contract_id,
            id_type=contract_id_type,
            period_end=period_end,
            period_start=period_start,
        ),
        [],
    )


def _contract_identifier(
    tags: _ContractTags, line_id: object
) -> tuple[Identifier | None, list[str]]:
    try:
        ContractPrimaryIdType(tags.id_type)
    except ValueError:
        return None, [f"line {line_id}: invalid contract-id-type: {tags.id_type}"]
    return Identifier(value=tags.contract_id, type=tags.id_type), []


def _contract_start_value(tags: _ContractTags, order: JsonObject, index: SnapshotIndex) -> object:
    if tags.period_start is not None:
        return tags.period_start
    fiscal_year = index.fiscal_years.get(str(order.get("fiscalYearId") or ""))
    if fiscal_year is not None:
        return fiscal_year.get("periodStart")
    return order.get("approvalDate")


def _contract_participation(
    tags: _ContractTags,
    order: JsonObject,
    index: SnapshotIndex,
    line_id: object,
) -> tuple[tuple[date, date] | None, list[str]]:
    start = iso_date(_contract_start_value(tags, order, index))
    end = iso_date(tags.period_end)
    if start is None:
        return None, [f"line {line_id}: missing contract period start"]
    if end is None:
        return None, [f"line {line_id}: invalid contract-period-end"]
    if end < start:
        return None, [f"line {line_id}: contract period ends before it starts"]
    return (start, end), []


def _contract_metadata(
    candidate: PoLineCandidate,
    index: SnapshotIndex,
    mapping: MappingConfig,
    institution: Institution,
) -> tuple[ContractData | None, list[str]]:
    line = candidate.line
    order = candidate.order
    instance = candidate.instance
    paid = candidate.paid
    warnings: list[str] = []
    line_id = line.get("id")
    tags, tag_warnings = _read_contract_tags(line, order)
    warnings.extend(tag_warnings)
    if tags is None:
        return None, warnings

    identifier, identifier_warnings = _contract_identifier(tags, line_id)
    warnings.extend(identifier_warnings)
    if identifier is None:
        return None, warnings

    participation, participation_warnings = _contract_participation(tags, order, index, line_id)
    warnings.extend(participation_warnings)
    if participation is None:
        return None, warnings
    start, end = participation

    cost_type, cost_warnings = classification.contract_cost_type(line, order)
    warnings.extend(cost_warnings)
    cost_data, cost_data_warnings = periods.contract_cost_data(
        paid,
        index,
        mapping,
        cost_type,
    )
    warnings.extend(cost_data_warnings)
    if cost_data is None:
        return None, warnings

    return (
        ContractData(
            contract_name=_title(line, instance),
            institution=institution,
            participation_from=start.isoformat(),
            participation_to=end.isoformat(),
            primary_identifier=identifier,
            cost_data=cost_data,
        ),
        warnings,
    )


def _publication_metadata(
    candidate: PoLineCandidate,
    index: SnapshotIndex,
    mapping: MappingConfig,
    institution: Institution,
) -> tuple[PublicationData | None, list[str]]:
    line = candidate.line
    order = candidate.order
    instance = candidate.instance
    paid = candidate.paid
    warnings: list[str] = []
    publication_type, type_warnings = classification.publication_type(
        line, order, instance, index, mapping
    )
    warnings.extend(type_warnings)
    if publication_type is None:
        if not type_warnings:
            warnings.append(f"line {line.get('id')}: missing publication type")
        return None, warnings

    cost_type, cost_warnings = classification.publication_cost_type(line, order)
    warnings.extend(cost_warnings)
    cost_data, cost_data_warnings = periods.publication_cost_data(
        paid,
        index,
        mapping,
        cost_type,
    )
    warnings.extend(cost_data_warnings)
    if cost_data is None:
        return None, warnings

    identity = _publication_identity(line, order, instance, index)
    if identity is None:
        warnings.append(f"line {line.get('id')}: missing primary identifier")
        return None, warnings
    primary, secondary, _ = identity
    return (
        PublicationData(
            institution=institution,
            publication_type=publication_type,
            primary_identifier=primary,
            cost_data=cost_data,
            secondary_identifiers=secondary,
        ),
        warnings,
    )


def map_records(
    snapshot: FolioSnapshot,
    mapping: MappingConfig,
    institution: Institution,
) -> tuple[list[PublicationData | ContractData], list[str]]:
    warnings = _encumbrance_warnings(snapshot)
    snapshot_index = build_index(snapshot)
    paid_by_line = periods.paid_invoice_lines(snapshot, snapshot_index)
    records: list[PublicationData | ContractData] = []

    for line in snapshot.order_lines:
        line_id = str(line.get("id") or "")
        paid = paid_by_line.get(line_id, [])
        if not paid:
            continue
        order = snapshot_index.orders.get(str(line.get("purchaseOrderId") or ""))
        if order is None:
            _add_warning(warnings, f"line {line_id}: missing purchase order")
            continue
        instance = snapshot_index.instances.get(str(line.get("instanceId") or ""), {})
        candidate = PoLineCandidate(line=line, order=order, instance=instance, paid=paid)
        if classification.route(line, order) == "contract":
            record, record_warnings = _contract_metadata(
                candidate, snapshot_index, mapping, institution
            )
        else:
            record, record_warnings = _publication_metadata(
                candidate, snapshot_index, mapping, institution
            )
        for warning in record_warnings:
            _add_warning(warnings, warning)
        if record is not None:
            records.append(record)

    return records, warnings
