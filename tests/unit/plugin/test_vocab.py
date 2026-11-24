from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from ibis_opencost.vocab import (
    CostType,
    IdentifierType,
    InstitutionIdType,
    InstitutionNameType,
    Medium,
    ResourceType,
    Scope,
)

ROOT = Path(__file__).parents[3]
XS = "{http://www.w3.org/2001/XMLSchema}"


def _values(path: Path, simple_type: str) -> set[str]:
    tree = ET.parse(path)
    node = tree.find(f".//{XS}simpleType[@name='{simple_type}']")
    assert node is not None, simple_type
    return {
        enumeration.attrib["value"]
        for enumeration in node.findall(f"{XS}restriction/{XS}enumeration")
    }


@pytest.mark.parametrize(
    ("enum", "simple_type", "schema"),
    [
        (ResourceType, "resource_type_vocab", "opencost_ibis.xsd"),
        (Medium, "resource_medium_vocab", "opencost_ibis.xsd"),
        (Scope, "resource_scope_vocab", "opencost_ibis.xsd"),
        (IdentifierType, "resource_identifier_vocab", "opencost_ibis.xsd"),
        (CostType, "resource_cost_type_vocab", "opencost_ibis.xsd"),
        (InstitutionNameType, "institution_name_type_vocab", "opencost_types.xsd"),
        (InstitutionIdType, "institution_id_type_vocab", "opencost_types.xsd"),
    ],
)
def test__vocab__matches_xsd_enum(enum, simple_type, schema):
    assert {item.value for item in enum} == _values(ROOT / "docs" / "xsd" / schema, simple_type)
