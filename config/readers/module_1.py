from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import Coalesce

from config.data.models import (
    AmountPaid,
    Contract,
    Import,
    Publication,
)


@dataclass(frozen=True)
class CurrencyTotal:
    currency: str
    paid: Decimal
    vat: Decimal


@dataclass(frozen=True)
class CategoryTotal:
    label: str
    currency: str
    paid: Decimal


@dataclass(frozen=True)
class SourceRun:
    name: str
    tenant: str
    uploaded_at: datetime


@dataclass(frozen=True)
class Module1Report:
    currency_totals: tuple[CurrencyTotal, ...]
    publication_count: int
    contract_count: int
    publication_types: tuple[CategoryTotal, ...]
    contract_cost_types: tuple[CategoryTotal, ...]
    active_sources: tuple[SourceRun, ...]


def _as_decimal(value: object) -> Decimal:
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _as_text(value: object) -> str:
    return value if isinstance(value, str) else str(value)


def _currency_totals() -> tuple[CurrencyTotal, ...]:
    rows = (
        AmountPaid.objects.filter(invoice__import_record__status=Import.Status.ACTIVE)
        .values("currency")
        .annotate(
            paid=Sum("amount"),
            vat=Coalesce(Sum("vat"), Decimal("0")),
        )
        .order_by("currency")
    )
    return tuple(
        CurrencyTotal(
            currency=_as_text(row["currency"]),
            paid=_as_decimal(row["paid"]),
            vat=_as_decimal(row["vat"]),
        )
        for row in rows
    )


def _publication_types() -> tuple[CategoryTotal, ...]:
    rows = (
        AmountPaid.objects.filter(
            invoice__import_record__status=Import.Status.ACTIVE,
            invoice__publication__isnull=False,
        )
        .values("invoice__publication__publication_type", "currency")
        .annotate(paid=Sum("amount"))
        .order_by("invoice__publication__publication_type", "currency")
    )
    return tuple(
        CategoryTotal(
            label=_as_text(row["invoice__publication__publication_type"]),
            currency=_as_text(row["currency"]),
            paid=_as_decimal(row["paid"]),
        )
        for row in rows
    )


def _contract_cost_types() -> tuple[CategoryTotal, ...]:
    rows = (
        AmountPaid.objects.filter(
            invoice__import_record__status=Import.Status.ACTIVE,
            invoice__contract__isnull=False,
        )
        .values("cost_type", "currency")
        .annotate(paid=Sum("amount"))
        .order_by("cost_type", "currency")
    )
    return tuple(
        CategoryTotal(
            label=_as_text(row["cost_type"]),
            currency=_as_text(row["currency"]),
            paid=_as_decimal(row["paid"]),
        )
        for row in rows
    )


def _active_sources() -> tuple[SourceRun, ...]:
    imports = (
        Import.objects.filter(status=Import.Status.ACTIVE)
        .select_related("source")
        .order_by("source__name")
    )
    return tuple(
        SourceRun(
            name=item.source.name,
            tenant=item.source.tenant,
            uploaded_at=item.uploaded_at,
        )
        for item in imports
    )


def module_1_report() -> Module1Report:
    return Module1Report(
        currency_totals=_currency_totals(),
        publication_count=Publication.objects.filter(
            import_record__status=Import.Status.ACTIVE
        ).count(),
        contract_count=Contract.objects.filter(import_record__status=Import.Status.ACTIVE).count(),
        publication_types=_publication_types(),
        contract_cost_types=_contract_cost_types(),
        active_sources=_active_sources(),
    )
