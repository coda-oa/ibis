from decimal import Decimal
from typing import cast

from ibis_opencost.model import (
    ContractAmountPaid,
    ContractCostData,
    ContractInvoiceData,
    ContractInvoiceGroup,
    PublicationAmountPaid,
    PublicationCostData,
    PublicationInvoiceData,
)
from ibis_opencost.vocab import (
    ContractCostType,
    PaymentStatus,
    PublicationCostType,
)

from ibis_folio.client import JsonObject
from ibis_folio.mapping import MappingConfig
from ibis_folio.snapshot import FolioSnapshot

from .helpers import date_part, decimal
from .index import SnapshotIndex

type PaidLine = tuple[JsonObject, JsonObject]


def paid_invoice_lines(snapshot: FolioSnapshot, index: SnapshotIndex) -> dict[str, list[PaidLine]]:
    result: dict[str, list[PaidLine]] = {}
    for invoice_line in snapshot.invoice_lines:
        invoice = index.invoices.get(str(invoice_line.get("invoiceId") or ""))
        if invoice is None or invoice.get("status") != "Paid":
            continue
        po_line_id = invoice_line.get("poLineId")
        if po_line_id is None:
            continue
        result.setdefault(str(po_line_id), []).append((invoice, invoice_line))
    return result


def _organization_name(index: SnapshotIndex, vendor_id: object) -> str | None:
    return index.organizations.get(str(vendor_id or ""))


def _adjustments(record: JsonObject) -> list[JsonObject]:
    raw = record.get("adjustments")
    if not isinstance(raw, list):
        return []
    return [adjustment for adjustment in raw if isinstance(adjustment, dict)]


def _adjustment_amount(adjustment: JsonObject, base: Decimal) -> Decimal:
    value = decimal(adjustment.get("value")) or Decimal(0)
    if str(adjustment.get("type") or "Amount").casefold() == "percentage":
        return base * value / Decimal(100)
    return value


def _line_subtotal(line: JsonObject) -> Decimal:
    subtotal = decimal(line.get("subTotal"))
    if subtotal is not None:
        return subtotal
    return decimal(line.get("total")) or Decimal(0)


def _invoice_label(invoice: JsonObject) -> str:
    return f"invoice {invoice.get('folioInvoiceNo')}"


def _line_adjustment_vat(
    invoice: JsonObject,
    line: JsonObject,
    mapping: MappingConfig,
    warnings: list[str],
) -> Decimal | None:
    vat = Decimal(0)
    base = _line_subtotal(line)
    for adjustment in _adjustments(line):
        adjustment_id = str(adjustment.get("adjustmentId") or "")
        if not mapping.is_vat_adjustment(adjustment_id):
            warnings.append(f"{_invoice_label(invoice)}: unsupported adjustment")
            return None
        vat += _adjustment_amount(adjustment, base)
    return vat


def _allocated_invoice_adjustment_vat(
    invoice: JsonObject,
    adjustment: JsonObject,
    line_subtotal: Decimal,
    total_subtotal: Decimal,
    line_count: int,
    mapping: MappingConfig,
    warnings: list[str],
) -> Decimal | None:
    adjustment_id = str(adjustment.get("adjustmentId") or "")
    if not mapping.is_vat_adjustment(adjustment_id):
        warnings.append(f"{_invoice_label(invoice)}: unsupported adjustment")
        return None

    amount = _adjustment_amount(adjustment, total_subtotal)
    if line_count == 1:
        return amount
    if adjustment.get("prorate") is not True:
        warnings.append(f"{_invoice_label(invoice)}: cannot allocate VAT")
        return None
    if total_subtotal == 0:
        warnings.append(f"{_invoice_label(invoice)}: cannot prorate VAT")
        return None
    return amount * line_subtotal / total_subtotal


def _invoice_adjustments_vat(
    invoice: JsonObject,
    line: JsonObject,
    lines: list[JsonObject],
    mapping: MappingConfig,
    warnings: list[str],
) -> Decimal | None:
    adjustments = _adjustments(invoice)
    if not adjustments:
        return Decimal(0)

    line_subtotal = _line_subtotal(line)
    total_subtotal = sum(
        (_line_subtotal(invoice_line) for invoice_line in lines),
        start=Decimal(0),
    )
    vat = Decimal(0)
    for adjustment in adjustments:
        allocated = _allocated_invoice_adjustment_vat(
            invoice,
            adjustment,
            line_subtotal,
            total_subtotal,
            len(lines),
            mapping,
            warnings,
        )
        if allocated is None:
            return None
        vat += allocated
    return vat


def _invoice_vat(
    invoice: JsonObject,
    line: JsonObject,
    lines: list[JsonObject],
    mapping: MappingConfig,
) -> tuple[Decimal | None, list[str]]:
    warnings: list[str] = []
    line_vat = _line_adjustment_vat(invoice, line, mapping, warnings)
    if line_vat is None:
        return None, warnings
    invoice_vat = _invoice_adjustments_vat(invoice, line, lines, mapping, warnings)
    if invoice_vat is None:
        return None, warnings
    return line_vat + invoice_vat, warnings


def _invoice_values(
    invoice: JsonObject,
    lines: list[JsonObject],
    index: SnapshotIndex,
    mapping: MappingConfig,
    cost_type: PublicationCostType | ContractCostType,
    amount_type: type[PublicationAmountPaid] | type[ContractAmountPaid],
) -> tuple[
    tuple[
        str | None,
        str | None,
        str,
        str | None,
        str | None,
        Decimal | None,
        tuple[PublicationAmountPaid | ContractAmountPaid, ...],
    ]
    | None,
    list[str],
]:
    warnings: list[str] = []
    currency = str(lines[0].get("currency") or invoice.get("currency") or "")
    if not currency:
        return None, [f"invoice {invoice.get('folioInvoiceNo')}: missing currency"]

    amounts: list[PublicationAmountPaid | ContractAmountPaid] = []
    for line in lines:
        vat, vat_warnings = _invoice_vat(invoice, line, lines, mapping)
        warnings.extend(vat_warnings)
        if vat is None:
            return None, warnings
        subtotal = decimal(line.get("subTotal"))
        total = decimal(line.get("total"))
        if subtotal is not None:
            net = subtotal
        elif total is not None:
            net = total - vat
        else:
            net = Decimal(0)
        if not isinstance(cost_type, (PublicationCostType, ContractCostType)):
            return None, warnings
        if amount_type is PublicationAmountPaid:
            amount: PublicationAmountPaid | ContractAmountPaid = PublicationAmountPaid(
                currency=currency,
                amount=net,
                cost_type=cast(PublicationCostType, cost_type),
                vat=vat if vat else None,
                payment_status=PaymentStatus.PAYMENT_COMPLETED,
                processing_date=date_part(invoice.get("paymentDate")),
            )
        else:
            amount = ContractAmountPaid(
                currency=currency,
                amount=net,
                cost_type=cast(ContractCostType, cost_type),
                vat=vat if vat else None,
                payment_status=PaymentStatus.PAYMENT_COMPLETED,
                processing_date=date_part(invoice.get("paymentDate")),
            )
        amounts.append(amount)

    amount_invoice = decimal(invoice.get("total"))
    if amount_invoice is None:
        amount_invoice = sum(
            (amount.amount + (amount.vat or Decimal(0)) for amount in amounts),
            start=Decimal(0),
        )
    return (
        str(invoice.get("folioInvoiceNo")) or None,
        _organization_name(index, invoice.get("vendorId")),
        currency,
        date_part(invoice.get("invoiceDate")),
        date_part(invoice.get("paymentDate")),
        amount_invoice,
        tuple(amounts),
    ), warnings


def publication_cost_data(
    paid: list[PaidLine],
    index: SnapshotIndex,
    mapping: MappingConfig,
    cost_type: PublicationCostType,
) -> tuple[PublicationCostData | None, list[str]]:
    warnings: list[str] = []
    by_invoice: dict[str, tuple[JsonObject, list[JsonObject]]] = {}
    for invoice, line in paid:
        invoice_id = str(invoice.get("id") or "")
        entry = by_invoice.setdefault(invoice_id, (invoice, []))
        entry[1].append(line)

    invoices: list[PublicationInvoiceData] = []
    for invoice, lines in by_invoice.values():
        values, invoice_warnings = _invoice_values(
            invoice, lines, index, mapping, cost_type, PublicationAmountPaid
        )
        warnings.extend(invoice_warnings)
        if values is None:
            continue
        number, creditor, currency, invoice_date, paid_date, amount_invoice, amounts = values
        if invoice_date is None and paid_date is None:
            warnings.append(f"invoice {invoice.get('folioInvoiceNo')}: missing invoice date")
            continue
        try:
            invoices.append(
                PublicationInvoiceData(
                    currency=currency,
                    amounts_paid=cast(tuple[PublicationAmountPaid, ...], amounts),
                    number=number,
                    creditor=creditor,
                    invoice_date=invoice_date,
                    paid_date=paid_date,
                    amount_invoice=amount_invoice,
                )
            )
        except ValueError as error:
            warnings.append(f"invoice {invoice.get('folioInvoiceNo')}: {error}")
    if not invoices:
        return None, warnings
    return PublicationCostData(invoices=tuple(invoices)), warnings


def contract_cost_data(
    paid: list[PaidLine],
    index: SnapshotIndex,
    mapping: MappingConfig,
    cost_type: ContractCostType,
) -> tuple[ContractCostData | None, list[str]]:
    warnings: list[str] = []
    by_invoice: dict[str, tuple[JsonObject, list[JsonObject]]] = {}
    for invoice, line in paid:
        invoice_id = str(invoice.get("id") or "")
        entry = by_invoice.setdefault(invoice_id, (invoice, []))
        entry[1].append(line)
    groups: dict[str, tuple[str, str, list[ContractInvoiceData]]] = {}

    for invoice, invoice_lines in by_invoice.values():
        invoice_id = str(invoice.get("id") or "")
        values, invoice_warnings = _invoice_values(
            invoice,
            invoice_lines,
            index,
            mapping,
            cost_type,
            ContractAmountPaid,
        )
        warnings.extend(invoice_warnings)
        if values is None:
            continue
        number, creditor, currency, invoice_date, paid_date, amount_invoice, amounts = values
        if invoice_date is None and paid_date is None:
            warnings.append(f"invoice {invoice.get('folioInvoiceNo')}: missing invoice date")
            continue
        try:
            invoice_data = ContractInvoiceData(
                currency=currency,
                amounts_paid=cast(tuple[ContractAmountPaid, ...], amounts),
                number=number,
                creditor=creditor,
                invoice_date=invoice_date,
                paid_date=paid_date,
                amount_invoice=amount_invoice,
            )
        except ValueError as error:
            warnings.append(f"invoice {invoice.get('folioInvoiceNo')}: {error}")
            continue

        fiscal_year = index.fiscal_years.get(str(invoice.get("fiscalYearId") or ""))
        if fiscal_year is not None:
            group_id = str(fiscal_year.get("code") or invoice.get("folioInvoiceNo") or invoice_id)
            period_from = date_part(fiscal_year.get("periodStart"))
            period_to = date_part(fiscal_year.get("periodEnd"))
        else:
            group_id = str(invoice.get("folioInvoiceNo") or invoice_id)
            period_from = invoice_date
            period_to = invoice_date
        if period_from is None or period_to is None:
            warnings.append(
                f"invoice {invoice.get('folioInvoiceNo')}: missing invoice group period"
            )
            continue
        entry = groups.setdefault(group_id, (period_from, period_to, []))
        entry[2].append(invoice_data)

    if not groups:
        return None, warnings
    invoice_groups = tuple(
        ContractInvoiceGroup(
            group_id=group_id,
            invoices_period_from=period_from,
            invoices_period_to=period_to,
            invoices=tuple(invoices),
        )
        for group_id, (period_from, period_to, invoices) in groups.items()
    )
    return ContractCostData(invoice_groups=invoice_groups), warnings
