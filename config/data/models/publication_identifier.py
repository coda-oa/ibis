from django.db import models

from .constants import PublicationIdentifierRole
from .publication import Publication


class PublicationIdentifier(models.Model):
    publication = models.ForeignKey(
        Publication,
        on_delete=models.CASCADE,
        related_name="identifiers",
    )
    role = models.CharField(
        max_length=16,
        choices=PublicationIdentifierRole.choices,
    )
    value = models.CharField(max_length=255)
    type = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["publication", "role", "value", "type"],
                name="unique_publication_identifier",
            )
        ]

    def __str__(self) -> str:
        return f"{self.type}: {self.value}"
