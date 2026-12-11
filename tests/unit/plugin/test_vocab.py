from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from ibis_opencost.vocab import (
    ContractCostType,
    ContractPaymentModel,
    ContractPrimaryIdType,
    ContractSecondaryIdType,
    InstitutionIdType,
    InstitutionNameType,
    PaymentMethod,
    PaymentStatus,
    PublicationCostType,
    PublicationPaymentModel,
    PublicationPrimaryIdType,
    PublicationSecondaryIdType,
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
    ("enum", "simple_type"),
    [
        (InstitutionNameType, "institution_name_type_vocab"),
        (InstitutionIdType, "institution_id_type_vocab"),
    ],
)
def test__vocab__matches_xsd_enum(enum, simple_type):
    assert {item.value for item in enum} == _values(
        ROOT / "docs" / "xsd" / "upstream" / "opencost-main" / "opencost_types.xsd",
        simple_type,
    )


@pytest.mark.parametrize(
    ("enum", "simple_type"),
    [
        (PublicationCostType, "publication_cost_type_vocab"),
        (ContractCostType, "contract_cost_type_vocab"),
        (PublicationPrimaryIdType, "publication_primary_id_vocab"),
        (PublicationSecondaryIdType, "publication_secondary_id_vocab"),
        (ContractPrimaryIdType, "contract_primary_identifier_vocab"),
        (ContractSecondaryIdType, "contract_secondary_id_vocab"),
        (PaymentStatus, "payment_status_type"),
        (PaymentMethod, "payment_method_type"),
        (PublicationPaymentModel, "publication_payment_model_type"),
        (ContractPaymentModel, "contract_payment_model_type"),
    ],
)
def test__profile_vocab__matches_xsd_enum(enum, simple_type):
    assert {item.value for item in enum} == _values(
        ROOT / "docs" / "xsd" / "opencost_types_ibis.xsd", simple_type
    )
