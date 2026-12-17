from django.db import models

from .import_record import Import
from .institution import Institution


class Publication(models.Model):
    import_record = models.ForeignKey(
        Import,
        on_delete=models.CASCADE,
        related_name="publications",
    )
    institution = models.ForeignKey(
        Institution,
        on_delete=models.CASCADE,
        related_name="publications",
    )
    publication_type = models.CharField(max_length=255)
    external_costsplitting = models.BooleanField(null=True, blank=True)

    def __str__(self) -> str:
        return self.publication_type
