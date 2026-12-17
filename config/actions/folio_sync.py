from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass

from django.db import connection, transaction

from config.data import models

from .folio_ports import LockFactory, XmlBuilder, XmlImporter
from .folio_settings import SyncSettings
from .import_normalizer import SnapshotCounts
from .module1_import import ImportStatus, import_module1_xml


class SyncInProgress(Exception):
    pass


@dataclass(frozen=True)
class SyncSummary:
    status: ImportStatus
    counts: dict[str, int]
    warnings: list[str]


def _counts(counts: SnapshotCounts) -> dict[str, int]:
    return {
        "publications": counts.publications,
        "contracts": counts.contracts,
        "institutions": counts.institutions,
        "invoices": counts.invoices,
        "invoice_groups": counts.invoice_groups,
        "amounts_paid": counts.amounts_paid,
    }


def _dedupe_warnings(warnings: list[str]) -> list[str]:
    result: list[str] = []
    for warning in warnings:
        if warning not in result:
            result.append(warning)
    return result


@contextmanager
def source_lock(source_name: str) -> Generator[None]:
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_try_advisory_xact_lock(hashtext(%s))",
                [f"ibis:module1:{source_name}"],
            )
            row = cursor.fetchone()
            if row is None or not row[0]:
                raise SyncInProgress(f"sync already in progress for source {source_name}")
        yield


def _ensure_source(
    settings: SyncSettings,
    source: models.Source | None,
) -> models.Source:
    if source is not None:
        if source.tenant != settings.folio_tenant:
            source.tenant = settings.folio_tenant
            source.save(update_fields=["tenant"])
        return source

    record, created = models.Source.objects.get_or_create(
        name=settings.source_name,
        defaults={"tenant": settings.folio_tenant},
    )
    if not created and record.tenant != settings.folio_tenant:
        record.tenant = settings.folio_tenant
        record.save(update_fields=["tenant"])
    return record


def sync_module1(
    settings: SyncSettings,
    *,
    builder: XmlBuilder,
    importer: XmlImporter = import_module1_xml,
    lock_factory: LockFactory = source_lock,
    source: models.Source | None = None,
) -> SyncSummary:
    with lock_factory(settings.source_name):
        source_record = _ensure_source(settings, source)
        raw_xml, builder_warnings = builder(settings)
        result = importer(raw_xml, source_record)
        warnings = _dedupe_warnings([*builder_warnings, *result.errors])
        return SyncSummary(
            status=result.status,
            counts=_counts(result.counts),
            warnings=warnings,
        )
