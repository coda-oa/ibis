from ibis_folio.mapper import map_records
from ibis_folio.mapping import MappingConfig
from ibis_opencost.model import ContractData, PublicationData
from ibis_opencost.vocab import ContractCostType, PublicationCostType

from tests.unit.plugin.folio_builders import (
    CONTRACT_TAGS,
    DEFAULT_MAPPING,
    INSTANCE_TYPE_TEXT,
    INSTITUTION,
    PUBLICATION_TYPE_BOOK,
    PUBLICATION_TYPE_JOURNAL,
    contract_line,
    contract_order,
    line,
    snapshot,
)


def test__map__one_time_line__routes_to_publication():
    records, _ = map_records(snapshot(), DEFAULT_MAPPING, INSTITUTION)

    assert isinstance(records[0], PublicationData)


def test__map__ongoing_line__routes_to_contract():
    records, _ = map_records(
        snapshot(
            order_lines=(contract_line(),),
            composite_orders=(contract_order(),),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert isinstance(records[0], ContractData)


def test__map__package_line__routes_to_contract():
    records, _ = map_records(
        snapshot(
            order_lines=(contract_line(isPackage=True),),
            composite_orders=(contract_order(orderType="One-Time"),),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert isinstance(records[0], ContractData)


def test__map__publication_type_from_material_type():
    records, _ = map_records(snapshot(), DEFAULT_MAPPING, INSTITUTION)

    publication = records[0]
    assert isinstance(publication, PublicationData)
    assert publication.publication_type == PUBLICATION_TYPE_BOOK


def test__map__publication_type_from_instance_type():
    mapping = MappingConfig(
        publication_type={"instance_type": {INSTANCE_TYPE_TEXT: PUBLICATION_TYPE_JOURNAL}},
        vat_adjustment_ids=frozenset(),
    )
    records, _ = map_records(snapshot(order_lines=(line(physical={}),)), mapping, INSTITUTION)

    publication = records[0]
    assert isinstance(publication, PublicationData)
    assert publication.publication_type == PUBLICATION_TYPE_JOURNAL


def test__map__publication_type_tag__overrides_configuration():
    records, _ = map_records(
        snapshot(
            order_lines=(
                line(tags={"tagList": [f"ibis:publication-type={PUBLICATION_TYPE_JOURNAL}"]}),
            )
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    publication = records[0]
    assert isinstance(publication, PublicationData)
    assert publication.publication_type == PUBLICATION_TYPE_JOURNAL


def test__map__missing_publication_type__warns_and_skips():
    mapping = MappingConfig(publication_type={}, vat_adjustment_ids=frozenset())
    records, warnings = map_records(
        snapshot(order_lines=(line(physical={}),)), mapping, INSTITUTION
    )

    assert records == []
    assert any("publication type" in warning for warning in warnings)


def test__map__conflicting_publication_type_tags__warns_and_skips():
    records, warnings = map_records(
        snapshot(
            order_lines=(
                line(
                    tags={
                        "tagList": [
                            f"ibis:publication-type={PUBLICATION_TYPE_BOOK}",
                            f"ibis:publication-type={PUBLICATION_TYPE_JOURNAL}",
                        ]
                    }
                ),
            )
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    assert records == []
    assert any("publication type" in warning for warning in warnings)


def test__map__publication_cost_type__is_other():
    records, _ = map_records(snapshot(), DEFAULT_MAPPING, INSTITUTION)

    publication = records[0]
    assert isinstance(publication, PublicationData)
    amount = publication.cost_data.invoices[0].amounts_paid[0]
    assert amount.cost_type == PublicationCostType.OTHER


def test__map__contract_cost_type__defaults_to_read():
    records, _ = map_records(
        snapshot(
            order_lines=(contract_line(),),
            composite_orders=(contract_order(),),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    contract = records[0]
    assert isinstance(contract, ContractData)
    amount = contract.cost_data.invoice_groups[0].invoices[0].amounts_paid[0]
    assert amount.cost_type == ContractCostType.READ


def test__map__contract_cost_type_tag__overrides_default():
    tags = {
        "tagList": [
            *CONTRACT_TAGS["tagList"],
            "ibis:contract-cost-type=service fee",
        ]
    }
    records, _ = map_records(
        snapshot(
            order_lines=(contract_line(tags=tags),),
            composite_orders=(contract_order(),),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    contract = records[0]
    assert isinstance(contract, ContractData)
    amount = contract.cost_data.invoice_groups[0].invoices[0].amounts_paid[0]
    assert amount.cost_type == ContractCostType.SERVICE_FEE
