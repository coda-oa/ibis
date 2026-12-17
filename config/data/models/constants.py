from django.db import models


class PublicationIdentifierRole(models.TextChoices):
    PRIMARY = "primary", "Primary"
    SECONDARY = "secondary", "Secondary"
    HOST_ITEM = "host_item", "Host item"


class ContractIdentifierRole(models.TextChoices):
    PRIMARY = "primary", "Primary"
    SECONDARY = "secondary", "Secondary"
