from dataclasses import dataclass
from decimal import Decimal

from ibis_opencost.vocab import (
    ContractCostType,
    ContractPaymentModel,
    ContractPrimaryIdType,
    InstitutionIdType,
    InstitutionNameType,
    PaymentMethod,
    PaymentStatus,
    PublicationCostType,
    PublicationPaymentModel,
    PublicationPrimaryIdType,
)


@dataclass(frozen=True)
class Institution:
    name: str
    name_type: InstitutionNameType = InstitutionNameType.FULL
    id_value: str | None = None
    id_type: InstitutionIdType | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("institution name must not be empty")
        if (self.id_value is None) != (self.id_type is None):
            raise ValueError("institution id value and type must be set together")


@dataclass(frozen=True)
class Identifier:
    value: str
    type: str

    def __post_init__(self) -> None:
        if not self.value.strip():
            raise ValueError("identifier value must not be empty")
        if not self.type.strip():
            raise ValueError("identifier type must not be empty")


@dataclass(frozen=True)
class BibliographicInformation:
    title: str
    publisher: str
    is_part_of: str | None = None

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("bibliographic title must not be empty")
        if not self.publisher.strip():
            raise ValueError("bibliographic publisher must not be empty")


@dataclass(frozen=True)
class PublicationPrimaryIdentifier:
    doi: str | None = None
    id: Identifier | None = None
    bibliographic_information: BibliographicInformation | None = None

    def __post_init__(self) -> None:
        choices = [self.doi, self.id, self.bibliographic_information]
        if sum(choice is not None for choice in choices) != 1:
            raise ValueError("exactly one publication primary identifier is required")
        if self.doi is not None and not self.doi.strip():
            raise ValueError("publication DOI must not be empty")
        if self.id is not None and self.id.type not in {
            item.value for item in PublicationPrimaryIdType
        }:
            raise ValueError(f"unsupported publication primary id type: {self.id.type}")


@dataclass(frozen=True)
class PublicationAmountPaid:
    currency: str
    amount: Decimal
    cost_type: PublicationCostType
    vat: Decimal | None = None
    payment_status: PaymentStatus | None = None
    payment_method: PaymentMethod | None = None
    payment_model: PublicationPaymentModel | None = None
    original_currency: str | None = None
    original_amount: Decimal | None = None
    gl_account: str | None = None
    paying_unit: str | None = None
    cost_centre: str | None = None
    transfer_reference: str | None = None
    comment: str | None = None
    processing_date: str | None = None

    def __post_init__(self) -> None:
        if not self.currency.strip():
            raise ValueError("amount paid currency must not be empty")


@dataclass(frozen=True)
class ContractAmountPaid:
    currency: str
    amount: Decimal
    cost_type: ContractCostType
    vat: Decimal | None = None
    payment_status: PaymentStatus | None = None
    payment_method: PaymentMethod | None = None
    payment_model: ContractPaymentModel | None = None
    original_currency: str | None = None
    original_amount: Decimal | None = None
    gl_account: str | None = None
    paying_unit: str | None = None
    cost_centre: str | None = None
    transfer_reference: str | None = None
    comment: str | None = None
    processing_date: str | None = None

    def __post_init__(self) -> None:
        if not self.currency.strip():
            raise ValueError("amount paid currency must not be empty")


@dataclass(frozen=True)
class PublicationInvoiceData:
    currency: str
    amounts_paid: tuple[PublicationAmountPaid, ...] = ()
    number: str | None = None
    creditor: str | None = None
    invoice_date: str | None = None
    paid_date: str | None = None
    amount_invoice: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.currency.strip():
            raise ValueError("invoice currency must not be empty")
        if not self.amounts_paid:
            raise ValueError("invoice must contain at least one amount paid")
        if self.invoice_date is None and self.paid_date is None:
            raise ValueError("invoice requires invoice_date or paid_date")


@dataclass(frozen=True)
class ContractInvoiceData:
    currency: str
    amounts_paid: tuple[ContractAmountPaid, ...] = ()
    number: str | None = None
    creditor: str | None = None
    invoice_date: str | None = None
    paid_date: str | None = None
    amount_invoice: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.currency.strip():
            raise ValueError("invoice currency must not be empty")
        if not self.amounts_paid:
            raise ValueError("invoice must contain at least one amount paid")
        if self.invoice_date is None and self.paid_date is None:
            raise ValueError("invoice requires invoice_date or paid_date")


@dataclass(frozen=True)
class PartOfContract:
    primary_identifier: Identifier
    group_id: str | None = None

    def __post_init__(self) -> None:
        if self.primary_identifier.type not in {item.value for item in ContractPrimaryIdType}:
            raise ValueError("contract primary identifier must be ESAC or opencostid")


@dataclass(frozen=True)
class PublicationCostData:
    invoices: tuple[PublicationInvoiceData, ...] = ()
    part_of_contract: PartOfContract | None = None

    def __post_init__(self) -> None:
        if not self.invoices and self.part_of_contract is None:
            raise ValueError("publication cost data requires invoice or part_of_contract")


@dataclass(frozen=True)
class PublicationData:
    institution: Institution
    publication_type: str
    primary_identifier: PublicationPrimaryIdentifier
    cost_data: PublicationCostData
    secondary_identifiers: tuple[Identifier, ...] = ()
    host_item_identifiers: tuple[Identifier, ...] = ()
    external_costsplitting: bool | None = None

    def __post_init__(self) -> None:
        if not self.publication_type.strip():
            raise ValueError("publication type must not be empty")


@dataclass(frozen=True)
class ContractInvoiceGroup:
    group_id: str
    invoices_period_from: str
    invoices_period_to: str
    invoices: tuple[ContractInvoiceData, ...] = ()

    def __post_init__(self) -> None:
        if not self.group_id.strip():
            raise ValueError("invoice group id must not be empty")
        if not self.invoices_period_from.strip() or not self.invoices_period_to.strip():
            raise ValueError("invoice group period must not be empty")


@dataclass(frozen=True)
class ContractCostData:
    invoice_groups: tuple[ContractInvoiceGroup, ...] = ()

    def __post_init__(self) -> None:
        if not self.invoice_groups:
            raise ValueError("contract cost data requires at least one invoice group")


@dataclass(frozen=True)
class ContractData:
    contract_name: str
    institution: Institution
    participation_from: str
    participation_to: str
    primary_identifier: Identifier
    cost_data: ContractCostData
    secondary_identifiers: tuple[Identifier, ...] = ()

    def __post_init__(self) -> None:
        if not self.contract_name.strip():
            raise ValueError("contract name must not be empty")
        if not self.participation_from.strip() or not self.participation_to.strip():
            raise ValueError("contract participation period must not be empty")
        if self.primary_identifier.type not in {item.value for item in ContractPrimaryIdType}:
            raise ValueError("contract primary identifier must be ESAC or opencostid")
