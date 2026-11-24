from pathlib import Path

import pytest
from ibis_folio.mapping import MappingConfig
from ibis_opencost.vocab import ResourceType, Scope

YAML = """
resource_type:
  statistical_code:
    DATABASE: database
  material_type:
    "  Buch  ": book
scope:
  fund_codes:
    KONSORT: consortial
"""


def test__mapping__normalizes_keys_and_reads_targets(tmp_path: Path):
    path = tmp_path / "mapping.yaml"
    path.write_text(YAML, encoding="utf-8")

    mapping = MappingConfig.load(path)

    assert mapping.lookup_resource_type("material_type", "buch") is ResourceType.BOOK
    assert mapping.lookup_scope("fund_codes", "konsort") is Scope.CONSORTIAL


def test__mapping__unknown_target__raises(tmp_path: Path):
    path = tmp_path / "mapping.yaml"
    path.write_text("resource_type:\n  material_type:\n    Buch: nope\n", encoding="utf-8")

    with pytest.raises(ValueError, match="invalid resource_type target"):
        MappingConfig.load(path)
