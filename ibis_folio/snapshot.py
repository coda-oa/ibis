from dataclasses import dataclass
from typing import Protocol

from .client import JsonObject
from .endpoints import COLLECTIONS


class FolioReader(Protocol):
    def get_all(
        self,
        path: str,
        collection_key: str,
        query: str | None = None,
    ) -> tuple[list[JsonObject], list[str]]: ...


@dataclass(frozen=True)
class FolioSnapshot:
    order_lines: tuple[JsonObject, ...] = ()
    composite_orders: tuple[JsonObject, ...] = ()
    organizations: tuple[JsonObject, ...] = ()
    invoices: tuple[JsonObject, ...] = ()
    invoice_lines: tuple[JsonObject, ...] = ()
    encumbrances: tuple[JsonObject, ...] = ()
    instances: tuple[JsonObject, ...] = ()
    acquisition_methods: tuple[JsonObject, ...] = ()
    material_types: tuple[JsonObject, ...] = ()
    instance_types: tuple[JsonObject, ...] = ()
    identifier_types: tuple[JsonObject, ...] = ()
    modes_of_issuance: tuple[JsonObject, ...] = ()
    statistical_codes: tuple[JsonObject, ...] = ()
    acquisition_units: tuple[JsonObject, ...] = ()
    fiscal_years: tuple[JsonObject, ...] = ()
    warnings: tuple[str, ...] = ()


def collect(client: FolioReader) -> FolioSnapshot:
    buckets: dict[str, tuple[JsonObject, ...]] = {}
    warnings: list[str] = []
    for collection in COLLECTIONS:
        records, collection_warnings = client.get_all(
            collection.path, collection.key, query=collection.query
        )
        buckets[collection.name] = tuple(records)
        warnings.extend(collection_warnings)
    return FolioSnapshot(**buckets, warnings=tuple(warnings))
