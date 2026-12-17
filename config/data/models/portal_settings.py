from django.db import models
from django.db.models import Q


class PortalSettings(models.Model):
    home_institution_name = models.CharField(max_length=255)
    home_institution_name_type = models.CharField(max_length=16, default="full")
    home_institution_id_value = models.CharField(max_length=255, blank=True)
    home_institution_id_type = models.CharField(max_length=16, blank=True)
    home_currency = models.CharField(max_length=3, default="EUR")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(pk=1),
                name="portal_settings_singleton",
            ),
            models.CheckConstraint(
                condition=Q(home_currency__regex=r"^[A-Z]{3}$"),
                name="portal_settings_currency_uppercase",
            ),
        ]

    def __str__(self) -> str:
        return self.home_institution_name
