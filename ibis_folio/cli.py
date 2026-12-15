import argparse
import os
from pathlib import Path

from ibis_opencost.model import Institution

from .config import FolioConfig
from .pipeline import build_module1_xml

DEFAULT_MAPPING_PATH = Path("config/ibis-mapping.yaml")


def _required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"missing required environment variable: {name}")
    return value


def _folio_config() -> FolioConfig:
    return FolioConfig(
        base_url=_required_env("FOLIO_BASE_URL"),
        tenant=_required_env("FOLIO_TENANT"),
        username=_required_env("FOLIO_USERNAME"),
        password=_required_env("FOLIO_PASSWORD"),
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Export Module 1 FOLIO data as openCost XML.")
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output XML file.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    config = _folio_config()
    institution = Institution(name=_required_env("IBIS_INSTITUTION_NAME"))
    mapping_path = Path(os.environ.get("IBIS_MAPPING_FILE", str(DEFAULT_MAPPING_PATH)))

    raw, warnings = build_module1_xml(
        config,
        mapping_path=mapping_path,
        institution=institution,
    )
    args.out.write_bytes(raw)
    for warning in warnings:
        print(f"warning: {warning}")
    return 0
