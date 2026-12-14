from decimal import Decimal

from ibis_opencost.model import (
    BibliographicInformation,
    ContractAmountPaid,
    ContractCostData,
    ContractData,
    ContractInvoiceData,
    ContractInvoiceGroup,
    Identifier,
    Institution,
    PublicationAmountPaid,
    PublicationCostData,
    PublicationData,
    PublicationInvoiceData,
    PublicationPrimaryIdentifier,
)
from ibis_opencost.vocab import (
    ContractCostType,
    ContractPaymentModel,
    ContractPrimaryIdType,
    InstitutionIdType,
    InstitutionNameType,
    PaymentStatus,
    PublicationCostType,
    PublicationPrimaryIdType,
)

DEFAULT_INSTITUTION = Institution(name="Example Library")
INSTITUTION_WITH_ROR = Institution(
    name="Example Library",
    name_type=InstitutionNameType.FULL,
    id_value="https://ror.org/example",
    id_type=InstitutionIdType.ROR,
)
DEFAULT_PUBLICATION_PRIMARY_IDENTIFIER = PublicationPrimaryIdentifier(
    bibliographic_information=BibliographicInformation(
        title="Example book",
        publisher="Example Press",
    )
)
DEFAULT_CONTRACT_PRIMARY_IDENTIFIER = Identifier(
    value="ESAC-EXAMPLE", type=ContractPrimaryIdType.ESAC
)


def publication_amount() -> PublicationAmountPaid:
    return PublicationAmountPaid(
        currency="EUR",
        amount=Decimal("100.00"),
        cost_type=PublicationCostType.OTHER,
    )


def publication_invoice() -> PublicationInvoiceData:
    return PublicationInvoiceData(
        currency="EUR",
        invoice_date="2026-12-01",
        amounts_paid=(publication_amount(),),
    )


DEFAULT_PUBLICATION_COST_DATA = PublicationCostData(invoices=(publication_invoice(),))


def publication_data(
    *,
    institution: Institution = DEFAULT_INSTITUTION,
    publication_type: str = "book",
    primary_identifier: PublicationPrimaryIdentifier = (DEFAULT_PUBLICATION_PRIMARY_IDENTIFIER),
    cost_data: PublicationCostData = DEFAULT_PUBLICATION_COST_DATA,
    secondary_identifiers: tuple[Identifier, ...] = (),
    host_item_identifiers: tuple[Identifier, ...] = (),
    external_costsplitting: bool | None = None,
) -> PublicationData:
    return PublicationData(
        institution=institution,
        publication_type=publication_type,
        primary_identifier=primary_identifier,
        cost_data=cost_data,
        secondary_identifiers=secondary_identifiers,
        host_item_identifiers=host_item_identifiers,
        external_costsplitting=external_costsplitting,
    )


def publication_with_booking_fields() -> PublicationData:
    return PublicationData(
        institution=INSTITUTION_WITH_ROR,
        publication_type="book",
        primary_identifier=PublicationPrimaryIdentifier(
            id=Identifier(value="9783110000000", type=PublicationPrimaryIdType.ISBN)
        ),
        secondary_identifiers=(Identifier(value="in00000000009", type="local"),),
        cost_data=PublicationCostData(
            invoices=(
                PublicationInvoiceData(
                    currency="EUR",
                    number="DG-1",
                    creditor="De Gruyter",
                    invoice_date="2026-11-10",
                    paid_date="2026-11-10",
                    amount_invoice=Decimal("120.00"),
                    amounts_paid=(
                        PublicationAmountPaid(
                            currency="EUR",
                            amount=Decimal("112.15"),
                            cost_type=PublicationCostType.OTHER,
                            vat=Decimal("7.85"),
                            payment_status=PaymentStatus.PAYMENT_COMPLETED,
                            cost_centre="KST-1",
                        ),
                    ),
                ),
            )
        ),
    )


def contract_amount() -> ContractAmountPaid:
    return ContractAmountPaid(
        currency="EUR",
        amount=Decimal("500.00"),
        cost_type=ContractCostType.READ,
    )


def contract_invoice() -> ContractInvoiceData:
    return ContractInvoiceData(
        currency="EUR",
        invoice_date="2026-01-15",
        amounts_paid=(contract_amount(),),
    )


def contract_invoice_group() -> ContractInvoiceGroup:
    return ContractInvoiceGroup(
        group_id="GROUP-1",
        invoices_period_from="2026-01-01",
        invoices_period_to="2026-12-31",
        invoices=(contract_invoice(),),
    )


DEFAULT_CONTRACT_COST_DATA = ContractCostData(invoice_groups=(contract_invoice_group(),))


def contract_with_invoice_group() -> ContractData:
    return ContractData(
        contract_name="Journal subscription",
        institution=INSTITUTION_WITH_ROR,
        participation_from="2026-01-01",
        participation_to="2026-12-31",
        primary_identifier=Identifier(value="ESAC-EXAMPLE", type=ContractPrimaryIdType.ESAC),
        cost_data=ContractCostData(
            invoice_groups=(
                ContractInvoiceGroup(
                    group_id="FY2026",
                    invoices_period_from="2026-01-01",
                    invoices_period_to="2026-12-31",
                    invoices=(
                        ContractInvoiceData(
                            currency="EUR",
                            number="54321",
                            creditor="Creditor 1",
                            invoice_date="2026-10-13",
                            amount_invoice=Decimal("1000.00"),
                            amounts_paid=(
                                ContractAmountPaid(
                                    currency="EUR",
                                    amount=Decimal("1000.00"),
                                    cost_type=ContractCostType.READ,
                                    payment_model=ContractPaymentModel.FLAT_RATE,
                                ),
                            ),
                        ),
                    ),
                ),
            )
        ),
    )


def contract_data(
    *,
    contract_name: str = "Example subscription",
    institution: Institution = DEFAULT_INSTITUTION,
    participation_from: str = "2026-01-01",
    participation_to: str = "2026-12-31",
    primary_identifier: Identifier = DEFAULT_CONTRACT_PRIMARY_IDENTIFIER,
    cost_data: ContractCostData = DEFAULT_CONTRACT_COST_DATA,
    secondary_identifiers: tuple[Identifier, ...] = (),
) -> ContractData:
    return ContractData(
        contract_name=contract_name,
        institution=institution,
        participation_from=participation_from,
        participation_to=participation_to,
        primary_identifier=primary_identifier,
        cost_data=cost_data,
        secondary_identifiers=secondary_identifiers,
    )
