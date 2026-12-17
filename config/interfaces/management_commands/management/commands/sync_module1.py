from dataclasses import replace
from pathlib import Path

from config.actions.folio_adapter import build_module1_xml
from config.actions.folio_settings import SyncSettings
from config.actions.folio_sync import sync_module1
from django.core.management.base import BaseCommand, CommandParser


class Command(BaseCommand):
    help = "Sync Module 1 FOLIO data into IBIS."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--source",
            default=None,
            help="Source name (default: IBIS_SOURCE_NAME or folio-diku).",
        )
        parser.add_argument(
            "--mapping",
            type=Path,
            default=None,
            help="Publication-type and VAT mapping file.",
        )

    def handle(self, *args: object, **options: object) -> None:
        source_name = options.get("source")
        settings = SyncSettings.from_env(
            source_name=source_name if isinstance(source_name, str) else None
        )
        mapping = options.get("mapping")
        if isinstance(mapping, Path):
            settings = replace(settings, mapping_path=mapping)

        summary = sync_module1(settings, builder=build_module1_xml)
        for name in sorted(summary.counts):
            self.stdout.write(f"{name}={summary.counts[name]}")
        for warning in summary.warnings:
            self.stdout.write(f"warning: {warning}")
