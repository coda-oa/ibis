from collections.abc import Mapping
from typing import TypeVar

from ibis_opencost.vocab import ContractCostType, PublicationCostType

from ibis_folio.client import JsonObject
from ibis_folio.mapping import MappingConfig, PublicationTypeLevel

from .helpers import tag_values
from .index import SnapshotIndex

PUBLICATION_TYPE_LEVELS: tuple[PublicationTypeLevel, ...] = (
    "statistical_code",
    "mode_of_issuance",
    "instance_type",
    "material_type",
)

CostTypeT = TypeVar("CostTypeT", PublicationCostType, ContractCostType)


def route(line: JsonObject, order: JsonObject | None) -> str:
    if order is not None and order.get("orderType") == "Ongoing":
        return "contract"
    if line.get("isPackage") is True:
        return "contract"
    return "publication"


def _unique_targets(
    mapping: MappingConfig,
    level: PublicationTypeLevel,
    names: list[str],
) -> set[str]:
    targets: set[str] = set()
    for name in names:
        target = mapping.lookup_publication_type(level, name)
        if target is not None:
            targets.add(target)
    return targets


def _level_targets(
    mapping: MappingConfig,
    level: PublicationTypeLevel,
    names: list[str],
) -> tuple[str | None, list[str]]:
    targets = _unique_targets(mapping, level, names)
    if len(targets) > 1:
        return None, [f"conflicting publication types at {level}: {sorted(targets)}"]
    if targets:
        return next(iter(targets)), []
    return None, []


def publication_type(
    line: JsonObject,
    order: JsonObject | None,
    instance: JsonObject,
    index: SnapshotIndex,
    mapping: MappingConfig,
) -> tuple[str | None, list[str]]:
    warnings: list[str] = []
    explicit = [value for value in tag_values(line, order, "publication-type")]
    unique_explicit = list(dict.fromkeys(explicit))
    if len(unique_explicit) > 1:
        return None, ["conflicting publication types in tags"]
    if unique_explicit:
        return unique_explicit[0], []

    statistical_ids = line.get("statisticalCodeIds")
    statistical_names = (
        [
            index.statistical_codes[record_id]
            for record_id in statistical_ids
            if isinstance(record_id, str)
            if record_id in index.statistical_codes
        ]
        if isinstance(statistical_ids, list)
        else []
    )
    physical = line.get("physical")
    material_type_id = physical.get("materialType") if isinstance(physical, Mapping) else None
    instance_names = {
        "mode_of_issuance": index.modes_of_issuance.get(
            str(instance.get("modeOfIssuanceId") or "")
        ),
        "instance_type": index.instance_types.get(str(instance.get("instanceTypeId") or "")),
        "material_type": index.material_types.get(str(material_type_id or "")),
    }
    level_names: dict[str, list[str]] = {
        "statistical_code": statistical_names,
        "mode_of_issuance": [
            name for name in [instance_names["mode_of_issuance"]] if name is not None
        ],
        "instance_type": [name for name in [instance_names["instance_type"]] if name is not None],
        "material_type": [name for name in [instance_names["material_type"]] if name is not None],
    }

    for level in PUBLICATION_TYPE_LEVELS:
        names = level_names[level]
        if not names:
            continue
        target, level_warnings = _level_targets(mapping, level, names)
        warnings.extend(level_warnings)
        if level_warnings:
            return None, warnings
        if target is not None:
            return target, warnings
    return None, warnings


def _cost_type_from_tag(
    line: JsonObject,
    order: JsonObject | None,
    key: str,
    enum: type[CostTypeT],
    default: CostTypeT,
) -> tuple[CostTypeT, list[str]]:
    values = list(dict.fromkeys(tag_values(line, order, key)))
    if not values:
        return default, []
    if len(values) > 1:
        return default, [f"conflicting {key} tags; using default"]
    try:
        return enum(values[0]), []
    except ValueError:
        return default, [f"invalid {key}: {values[0]}; using default"]


def publication_cost_type(
    line: JsonObject, order: JsonObject | None
) -> tuple[PublicationCostType, list[str]]:
    return _cost_type_from_tag(
        line,
        order,
        "publication-cost-type",
        PublicationCostType,
        PublicationCostType.OTHER,
    )


def contract_cost_type(
    line: JsonObject, order: JsonObject | None
) -> tuple[ContractCostType, list[str]]:
    return _cost_type_from_tag(
        line,
        order,
        "contract-cost-type",
        ContractCostType,
        ContractCostType.READ,
    )
