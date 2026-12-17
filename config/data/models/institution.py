from django.db import models

from .import_record import Import


class Institution(models.Model):
    import_record = models.ForeignKey(
        Import,
        on_delete=models.CASCADE,
        related_name="institutions",
    )
    name = models.CharField(max_length=255)
    name_type = models.CharField(max_length=16, default="full")
    id_value = models.CharField(max_length=255, blank=True)
    id_type = models.CharField(max_length=16, blank=True)

    def __str__(self) -> str:
        return self.name
