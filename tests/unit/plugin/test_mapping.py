from pathlib import Path

import pytest
from ibis_folio.mapping import MappingConfig

FIXTURES = Path(__file__).parents[2] / "fixtures" / "opencost"
VALID_MAPPING = FIXTURES / "mapping-valid.yml"
UNKNOWN_LEVEL_MAPPING = FIXTURES / "mapping-invalid-unknown-level.yml"
NON_STRING_TARGET_MAPPING = FIXTURES / "mapping-invalid-non-string-target.yml"


def test__mapping__normalizes_keys_and_reads_targets():
    mapping = MappingConfig.load(VALID_MAPPING)

    assert mapping.lookup_publication_type("material_type", "buch") == "book"
    assert mapping.lookup_publication_type("instance_type", "text") == "journal"


def test__mapping__vat_adjustment_is_recognized():
    mapping = MappingConfig.load(VALID_MAPPING)

    assert mapping.is_vat_adjustment("adjustment-vat-1")
    assert not mapping.is_vat_adjustment("adjustment-other")


def test__mapping__unknown_level__raises():
    with pytest.raises(ValueError, match="unknown publication_type level"):
        MappingConfig.load(UNKNOWN_LEVEL_MAPPING)


def test__mapping__non_string_target__raises():
    with pytest.raises(TypeError, match="must be a string"):
        MappingConfig.load(NON_STRING_TARGET_MAPPING)
