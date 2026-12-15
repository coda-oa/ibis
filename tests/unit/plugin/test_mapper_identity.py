from ibis_folio.mapper import map_records
from ibis_opencost.model import PublicationData
from ibis_opencost.vocab import (
    PublicationPrimaryIdType,
    PublicationSecondaryIdType,
)

from tests.unit.plugin.folio_builders import (
    BOOK_TITLE,
    DEFAULT_MAPPING,
    DOI_TYPE_ID,
    DOI_VALUE,
    INSTANCE_ID,
    INSTANCE_TITLE,
    INSTITUTION,
    ISBN_TYPE_ID,
    ISBN_VALUE,
    PUBLICATION_TYPE_BOOK,
    VENDOR_NAME,
    line,
    snapshot,
)


def test__map__paid_line__produces_publication():
    records, warnings = map_records(snapshot(), DEFAULT_MAPPING, INSTITUTION)

    assert warnings == []
    assert len(records) == 1
    publication = records[0]
    assert isinstance(publication, PublicationData)
    assert publication.publication_type == PUBLICATION_TYPE_BOOK
    assert publication.institution == INSTITUTION
    assert publication.primary_identifier.id is not None
    assert publication.primary_identifier.id.value == ISBN_VALUE
    assert publication.primary_identifier.id.type == PublicationPrimaryIdType.ISBN.value


def test__map__approved_line_without_paid_invoice__is_skipped():
    records, warnings = map_records(
        snapshot(invoices=(), invoice_lines=()), DEFAULT_MAPPING, INSTITUTION
    )

    assert records == []
    assert warnings == []


def test__map__no_primary_id__uses_bibliographic_information():
    records, _ = map_records(
        snapshot(order_lines=(line(details={"productIds": []}),)),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    publication = records[0]
    assert isinstance(publication, PublicationData)
    information = publication.primary_identifier.bibliographic_information
    assert information is not None
    assert information.title == BOOK_TITLE
    assert information.publisher == VENDOR_NAME


def test__map__title_fallback__uses_instance_title():
    records, _ = map_records(
        snapshot(
            order_lines=(
                line(
                    titleOrPackage="",
                    instanceId=INSTANCE_ID,
                    details={"productIds": []},
                ),
            ),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    publication = records[0]
    assert isinstance(publication, PublicationData)
    information = publication.primary_identifier.bibliographic_information
    assert information is not None
    assert information.title == INSTANCE_TITLE


def test__map__doi__is_preferred_over_isbn():
    records, _ = map_records(
        snapshot(
            order_lines=(
                line(
                    details={
                        "productIds": [
                            {
                                "productId": ISBN_VALUE,
                                "productIdType": ISBN_TYPE_ID,
                            },
                            {
                                "productId": DOI_VALUE,
                                "productIdType": DOI_TYPE_ID,
                            },
                        ]
                    }
                ),
            ),
        ),
        DEFAULT_MAPPING,
        INSTITUTION,
    )

    publication = records[0]
    assert isinstance(publication, PublicationData)
    assert publication.primary_identifier.doi == DOI_VALUE
    assert publication.secondary_identifiers[0].type == PublicationSecondaryIdType.ISBN.value
