from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal, cast

import yaml
from ibis_opencost.vocab import ResourceType, Scope

type ResourceTypeLevel = Literal[
    "statistical_code",
    "mode_of_issuance",
    "instance_type",
    "material_type",
]
type ScopeLevel = Literal["fund_codes", "acquisition_units"]
type ResourceTypeMap = Mapping[ResourceTypeLevel, Mapping[str, ResourceType]]
type ScopeMap = Mapping[ScopeLevel, Mapping[str, Scope]]

RESOURCE_TYPE_LEVELS: frozenset[ResourceTypeLevel] = frozenset(
    {
        "statistical_code",
        "mode_of_issuance",
        "instance_type",
        "material_type",
    }
)
SCOPE_LEVELS: frozenset[ScopeLevel] = frozenset({"fund_codes", "acquisition_units"})


def _normalize(value: str) -> str:
    return value.strip().casefold()


def _section[Level: str, Target: StrEnum](
    raw: Mapping[str, object],
    name: str,
    allowed_levels: frozenset[Level],
    target_enum: type[Target],
) -> dict[Level, dict[str, Target]]:
    raw_section = raw.get(name)
    if raw_section is None:
        return {}
    if not isinstance(raw_section, Mapping):
        raise TypeError(f"{name} must be a mapping")

    result: dict[Level, dict[str, Target]] = {}
    for raw_level, entries in raw_section.items():
        if not isinstance(raw_level, str) or raw_level not in allowed_levels:
            raise ValueError(f"unknown {name} level: {raw_level}")
        level = cast(Level, raw_level)
        if not isinstance(entries, Mapping):
            raise TypeError(f"{name}.{level} must be a mapping")

        mapping: dict[str, Target] = {}
        for source_value, target in entries.items():
            try:
                parsed_target = target_enum(str(target))
            except ValueError as error:
                raise ValueError(f"invalid {name} target: {target}") from error
            mapping[_normalize(str(source_value))] = parsed_target
        result[level] = mapping
    return result


@dataclass(frozen=True)
class MappingConfig:
    resource_type: ResourceTypeMap
    scope: ScopeMap

    @classmethod
    def load(cls, path: Path) -> MappingConfig:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, Mapping):
            raise TypeError("mapping file must contain a mapping")
        raw = cast("Mapping[str, object]", loaded)
        return cls(
            resource_type=_section(
                raw,
                "resource_type",
                RESOURCE_TYPE_LEVELS,
                ResourceType,
            ),
            scope=_section(raw, "scope", SCOPE_LEVELS, Scope),
        )

    def lookup_resource_type(self, level: ResourceTypeLevel, value: str) -> ResourceType | None:
        return self.resource_type.get(level, {}).get(_normalize(value))

    def lookup_scope(self, level: ScopeLevel, value: str) -> Scope | None:
        return self.scope.get(level, {}).get(_normalize(value))
