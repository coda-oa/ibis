from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

import yaml

type PublicationTypeLevel = Literal[
    "statistical_code",
    "mode_of_issuance",
    "instance_type",
    "material_type",
]
type PublicationTypeMap = Mapping[PublicationTypeLevel, Mapping[str, str]]

PUBLICATION_TYPE_LEVELS: frozenset[PublicationTypeLevel] = frozenset(
    {
        "statistical_code",
        "mode_of_issuance",
        "instance_type",
        "material_type",
    }
)


def _normalize(value: str) -> str:
    return value.strip().casefold()


def _optional_mapping(raw: Mapping[str, object], key: str) -> Mapping[object, object] | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise TypeError(f"{key} must be a mapping")
    return value


def _publication_type_level(raw_level: object) -> PublicationTypeLevel:
    if not isinstance(raw_level, str) or raw_level not in PUBLICATION_TYPE_LEVELS:
        raise ValueError(f"unknown publication_type level: {raw_level}")
    return raw_level


def _publication_type_source(level: PublicationTypeLevel, value: object) -> str:
    if not isinstance(value, str):
        raise TypeError(f"publication_type.{level} source values must be strings")
    return _normalize(value)


def _publication_type_target(level: PublicationTypeLevel, value: object) -> str:
    if not isinstance(value, str):
        raise TypeError(f"publication_type.{level} targets must be a string")
    return value


def _publication_type_entries(level: PublicationTypeLevel, entries: object) -> dict[str, str]:
    if not isinstance(entries, Mapping):
        raise TypeError(f"publication_type.{level} must be a mapping")
    return {
        _publication_type_source(level, source_value): _publication_type_target(level, target)
        for source_value, target in entries.items()
    }


def _publication_type_section(
    raw: Mapping[str, object],
) -> dict[PublicationTypeLevel, dict[str, str]]:
    raw_section = _optional_mapping(raw, "publication_type")
    if raw_section is None:
        return {}

    result: dict[PublicationTypeLevel, dict[str, str]] = {}
    for raw_level, entries in raw_section.items():
        level = _publication_type_level(raw_level)
        result[level] = _publication_type_entries(level, entries)
    return result


def _vat_adjustment_id(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError("vat.adjustment_ids must contain strings")
    adjustment_id = value.strip()
    if not adjustment_id:
        raise ValueError("vat.adjustment_ids must not contain empty values")
    return adjustment_id


def _vat_adjustment_ids(raw: Mapping[str, object]) -> frozenset[str]:
    raw_vat = _optional_mapping(raw, "vat")
    if raw_vat is None:
        return frozenset()

    raw_ids = raw_vat.get("adjustment_ids")
    if raw_ids is None:
        return frozenset()
    if not isinstance(raw_ids, list):
        raise TypeError("vat.adjustment_ids must be a list")

    return frozenset(_vat_adjustment_id(value) for value in raw_ids)


@dataclass(frozen=True)
class MappingConfig:
    publication_type: PublicationTypeMap
    vat_adjustment_ids: frozenset[str]

    @classmethod
    def load(cls, path: Path) -> MappingConfig:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, Mapping):
            raise TypeError("mapping file must contain a mapping")
        raw = cast(Mapping[str, object], loaded)
        return cls(
            publication_type=_publication_type_section(raw),
            vat_adjustment_ids=_vat_adjustment_ids(raw),
        )

    def lookup_publication_type(self, level: PublicationTypeLevel, value: str) -> str | None:
        return self.publication_type.get(level, {}).get(_normalize(value))

    def is_vat_adjustment(self, adjustment_id: str) -> bool:
        return adjustment_id.strip() in self.vat_adjustment_ids
