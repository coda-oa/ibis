from django.db import models

from .contract import Contract


class InvoiceGroup(models.Model):
    contract = models.ForeignKey(
        Contract,
        on_delete=models.CASCADE,
        related_name="invoice_groups",
    )
    group_id = models.CharField(max_length=255)
    invoices_period_from = models.CharField(max_length=10)
    invoices_period_to = models.CharField(max_length=10)

    def __str__(self) -> str:
        return self.group_id
