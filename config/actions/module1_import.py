import hashlib
from dataclasses import dataclass, field
from enum import StrEnum
from xml.etree import ElementTree as ET

from django.db import transaction

from config.data import models

from .import_normalizer import SnapshotCounts, normalize
from .import_validation import institution_names, validate


class ImportStatus(StrEnum):
    IMPORTED = "imported"
    UNCHANGED = "unchanged"
    INVALID = "invalid"


@dataclass
class ImportResult:
    status: ImportStatus
    import_id: int | None = None
    errors: list[str] = field(default_factory=list)
    counts: SnapshotCounts = field(default_factory=SnapshotCounts)


def _validate_institutions(root: ET.Element) -> list[str]:
    settings = models.PortalSettings.objects.first()
    if settings is None:
        return ["portal settings are not configured"]
    home_name = settings.home_institution_name.strip().casefold()
    errors = [
        f"institution {name!r} does not match home institution {settings.home_institution_name!r}"
        for name in institution_names(root)
        if name.casefold() != home_name
    ]
    return errors


def import_module1_xml(
    raw_xml: str | bytes,
    source: models.Source,
) -> ImportResult:
    raw_text = raw_xml.decode("utf-8") if isinstance(raw_xml, bytes) else raw_xml
    errors = validate(raw_text)
    if errors:
        return ImportResult(status=ImportStatus.INVALID, errors=errors)

    root = ET.fromstring(raw_text)
    institution_errors = _validate_institutions(root)
    if institution_errors:
        return ImportResult(status=ImportStatus.INVALID, errors=institution_errors)

    payload = raw_text.encode("utf-8")
    content_hash = hashlib.sha256(payload).hexdigest()
    previous = models.Import.objects.filter(
        source=source,
        status=models.Import.Status.ACTIVE,
    ).first()
    if previous is not None and previous.content_hash == content_hash:
        return ImportResult(
            status=ImportStatus.UNCHANGED,
            import_id=previous.pk,
        )

    with transaction.atomic():
        if previous is not None:
            models.Publication.objects.filter(import_record=previous).delete()
            models.Contract.objects.filter(import_record=previous).delete()
            models.Institution.objects.filter(import_record=previous).delete()
            previous.status = models.Import.Status.REPLACED
            previous.save(update_fields=["status"])
        record = models.Import.objects.create(
            source=source,
            raw_xml=raw_text,
            content_hash=content_hash,
            status=models.Import.Status.ACTIVE,
        )
        counts = normalize(record, root)

    return ImportResult(
        status=ImportStatus.IMPORTED,
        import_id=record.pk,
        counts=counts,
    )
