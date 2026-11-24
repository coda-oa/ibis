from dataclasses import dataclass
from decimal import Decimal

from ibis_opencost.vocab import (
    CostType,
    IdentifierType,
    InstitutionIdType,
    InstitutionNameType,
    Medium,
    ResourceType,
    Scope,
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
    type: IdentifierType


@dataclass(frozen=True)
class AmountPaid:
    currency: str
    amount: Decimal
    cost_type: CostType
    vat: Decimal | None = None


@dataclass(frozen=True)
class InvoiceData:
    number: str | None
    creditor: str | None
    currency: str
    invoice_date: str
    paid_date: str | None
    amount_invoice: Decimal | None
    amounts_paid: tuple[AmountPaid, ...]


@dataclass(frozen=True)
class CostPeriodData:
    group_id: str
    period_from: str
    period_to: str
    invoices: tuple[InvoiceData, ...] = ()


@dataclass(frozen=True)
class AmountReserved:
    currency: str
    amount: Decimal
    cost_type: CostType
    fiscal_year: str | None = None


@dataclass(frozen=True)
class ResourceData:
    name: str
    resource_type: ResourceType
    medium: Medium
    institution: Institution
    identifiers: tuple[Identifier, ...] = ()
    scope: Scope | None = None
    vendor: str | None = None
    cost_periods: tuple[CostPeriodData, ...] = ()
    amounts_reserved: tuple[AmountReserved, ...] = ()
