from django.db import models


class Source(models.Model):
    name = models.CharField(max_length=255)
    tenant = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["name"],
                name="unique_source_name",
            )
        ]

    def __str__(self) -> str:
        return self.name
