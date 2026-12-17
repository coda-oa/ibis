from django.db import models
from django.db.models import Q

from .invoice import Invoice


class AmountPaid(models.Model):
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="amounts_paid",
    )
    currency = models.CharField(max_length=3)
    amount = models.DecimalField(max_digits=18, decimal_places=4)
    vat = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    cost_type = models.CharField(max_length=64)
    payment_status = models.CharField(max_length=64, blank=True)
    payment_method = models.CharField(max_length=64, blank=True)
    payment_model = models.CharField(max_length=64, blank=True)
    original_currency = models.CharField(max_length=3, blank=True)
    original_amount = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    gl_account = models.CharField(max_length=64, blank=True)
    paying_unit = models.CharField(max_length=255, blank=True)
    cost_centre = models.CharField(max_length=255, blank=True)
    transfer_reference = models.CharField(max_length=255, blank=True)
    comment = models.TextField(blank=True)
    processing_date = models.CharField(max_length=10, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(currency__regex=r"^[A-Z]{3}$"),
                name="amount_paid_currency_uppercase",
            )
        ]

    def __str__(self) -> str:
        return f"{self.currency} {self.amount}"
