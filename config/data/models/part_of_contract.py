from django.db import models

from .publication import Publication


class PartOfContract(models.Model):
    publication = models.OneToOneField(
        Publication,
        on_delete=models.CASCADE,
        related_name="part_of_contract",
    )
    contract_primary_value = models.CharField(max_length=255)
    contract_primary_type = models.CharField(max_length=64)
    group_id = models.CharField(max_length=255, blank=True)

    def __str__(self) -> str:
        return f"{self.contract_primary_type}: {self.contract_primary_value}"
