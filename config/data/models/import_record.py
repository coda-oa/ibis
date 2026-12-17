from django.db import models
from django.db.models import Q

from .source import Source


class Import(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REPLACED = "replaced", "Replaced"

    source = models.ForeignKey(
        Source,
        on_delete=models.CASCADE,
        related_name="imports",
    )
    raw_xml = models.TextField()
    content_hash = models.CharField(max_length=64)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source"],
                condition=Q(status="active"),
                name="unique_active_import_per_source",
            )
        ]

    def __str__(self) -> str:
        return f"{self.source} ({self.status})"
