from django.db import models

from .import_record import Import
from .institution import Institution


class Contract(models.Model):
    import_record = models.ForeignKey(
        Import,
        on_delete=models.CASCADE,
        related_name="contracts",
    )
    institution = models.ForeignKey(
        Institution,
        on_delete=models.CASCADE,
        related_name="contracts",
    )
    contract_name = models.CharField(max_length=255)
    participation_from = models.CharField(max_length=10)
    participation_to = models.CharField(max_length=10)

    def __str__(self) -> str:
        return self.contract_name
