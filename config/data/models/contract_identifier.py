from django.db import models

from .constants import ContractIdentifierRole
from .contract import Contract


class ContractIdentifier(models.Model):
    contract = models.ForeignKey(
        Contract,
        on_delete=models.CASCADE,
        related_name="identifiers",
    )
    role = models.CharField(
        max_length=16,
        choices=ContractIdentifierRole.choices,
    )
    value = models.CharField(max_length=255)
    type = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["contract", "role", "value", "type"],
                name="unique_contract_identifier",
            )
        ]

    def __str__(self) -> str:
        return f"{self.type}: {self.value}"
