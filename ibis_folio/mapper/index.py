from collections.abc import Mapping
from dataclasses import dataclass

from ibis_folio.client import JsonObject
from ibis_folio.snapshot import FolioSnapshot

from .helpers import normalize_type


def _record_map(records: tuple[JsonObject, ...]) -> dict[str, JsonObject]:
    return {str(record.get("id")): record for record in records if record.get("id") is not None}


def _name_map(records: tuple[JsonObject, ...]) -> dict[str, str]:
    result: dict[str, str] = {}
    for record in records:
        record_id = record.get("id")
        name = record.get("name")
        if record_id is not None and isinstance(name, str) and name:
            result[str(record_id)] = name
    return result


@dataclass(frozen=True)
class SnapshotIndex:
    orders: Mapping[str, JsonObject]
    instances: Mapping[str, JsonObject]
    invoices: Mapping[str, JsonObject]
    fiscal_years: Mapping[str, JsonObject]
    organizations: Mapping[str, str]
    identifier_types: Mapping[str, str]
    material_types: Mapping[str, str]
    instance_types: Mapping[str, str]
    modes_of_issuance: Mapping[str, str]
    statistical_codes: Mapping[str, str]


def build_index(snapshot: FolioSnapshot) -> SnapshotIndex:
    return SnapshotIndex(
        orders=_record_map(snapshot.composite_orders),
        instances=_record_map(snapshot.instances),
        invoices=_record_map(snapshot.invoices),
        fiscal_years=_record_map(snapshot.fiscal_years),
        organizations=_name_map(snapshot.organizations),
        identifier_types={
            record_id: normalize_type(name)
            for record_id, name in _name_map(snapshot.identifier_types).items()
        },
        material_types=_name_map(snapshot.material_types),
        instance_types=_name_map(snapshot.instance_types),
        modes_of_issuance=_name_map(snapshot.modes_of_issuance),
        statistical_codes=_name_map(snapshot.statistical_codes),
    )
