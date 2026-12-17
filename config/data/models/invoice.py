from django.db import models
from django.db.models import Q

from .contract import Contract
from .import_record import Import
from .invoice_group import InvoiceGroup
from .publication import Publication


class Invoice(models.Model):
    import_record = models.ForeignKey(
        Import,
        on_delete=models.CASCADE,
        related_name="invoices",
    )
    publication = models.ForeignKey(
        Publication,
        on_delete=models.CASCADE,
        related_name="invoices",
        null=True,
        blank=True,
    )
    contract = models.ForeignKey(
        Contract,
        on_delete=models.CASCADE,
        related_name="invoices",
        null=True,
        blank=True,
    )
    invoice_group = models.ForeignKey(
        InvoiceGroup,
        on_delete=models.CASCADE,
        related_name="invoices",
        null=True,
        blank=True,
    )
    invoice_number = models.CharField(max_length=255, blank=True)
    creditor = models.CharField(max_length=255, blank=True)
    currency = models.CharField(max_length=3)
    invoice_date = models.CharField(max_length=10, blank=True)
    paid_date = models.CharField(max_length=10, blank=True)
    amount_invoice = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        publication__isnull=False,
                        contract__isnull=True,
                        invoice_group__isnull=True,
                    )
                    | Q(
                        publication__isnull=True,
                        contract__isnull=False,
                        invoice_group__isnull=False,
                    )
                ),
                name="invoice_exactly_one_owner",
            )
        ]

    def __str__(self) -> str:
        return self.invoice_number or str(self.pk)
