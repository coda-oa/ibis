import pytest
from ibis_opencost.model import (
    Identifier,
    PartOfContract,
    PublicationCostData,
    PublicationPrimaryIdentifier,
)
from ibis_opencost.vocab import PublicationPrimaryIdType

from tests.unit.plugin.builders import (
    contract_data,
    publication_amount,
    publication_data,
)


def test__publication_primary_identifier__two_choices__raises():
    with pytest.raises(ValueError, match="exactly one"):
        PublicationPrimaryIdentifier(
            doi="10.1234/example",
            id=Identifier(value="9783110000000", type=PublicationPrimaryIdType.ISBN),
        )


def test__publication_primary_identifier__unsupported_id_type__raises():
    with pytest.raises(ValueError, match="publication primary id"):
        PublicationPrimaryIdentifier(
            id=Identifier(value="1234-5678", type="issn"),
        )


def test__publication_cost_data__without_invoice_or_contract__raises():
    with pytest.raises(ValueError, match="invoice or part_of_contract"):
        PublicationCostData()


def test__publication_amount_paid__internal_fields__default_to_none():
    amount = publication_amount()

    assert amount.payment_status is None
    assert amount.payment_model is None
    assert amount.cost_centre is None


def test__publication_data__bibliographic_information__is_valid():
    publication = publication_data()

    assert publication.publication_type == "book"
    assert publication.primary_identifier.bibliographic_information is not None


def test__contract_data__local_primary_identifier__raises():
    with pytest.raises(ValueError, match="ESAC or opencostid"):
        contract_data(
            primary_identifier=Identifier(value="LOCAL-1", type="local"),
        )


def test__contract_data__esac_primary_identifier__is_valid():
    contract = contract_data()

    assert contract.primary_identifier.value == "ESAC-EXAMPLE"
    assert contract.cost_data.invoice_groups[0].group_id == "GROUP-1"


def test__part_of_contract__local_primary_identifier__raises():
    with pytest.raises(ValueError, match="ESAC or opencostid"):
        PartOfContract(primary_identifier=Identifier(value="LOCAL-1", type="local"))
