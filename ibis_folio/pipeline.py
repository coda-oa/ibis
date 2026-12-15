from pathlib import Path

from ibis_opencost.model import Institution

from .client import FolioClient
from .config import FolioConfig
from .mapper import map_records
from .mapping import MappingConfig
from .snapshot import FolioReader, collect
from .writer import write_xml


def _dedupe(warnings: list[str]) -> list[str]:
    result: list[str] = []
    for warning in warnings:
        if warning not in result:
            result.append(warning)
    return result


def build_module1_xml(
    config: FolioConfig,
    *,
    client: FolioReader | None = None,
    schema_path: Path = Path("docs/xsd/opencost_ibis.xsd"),
    mapping_path: Path = Path("config/ibis-mapping.yaml"),
    institution: Institution,
) -> tuple[bytes, list[str]]:
    mapping = MappingConfig.load(mapping_path)
    if client is None:
        with FolioClient(config) as folio_client:
            snapshot = collect(folio_client)
    else:
        snapshot = collect(client)

    records, mapper_warnings = map_records(snapshot, mapping, institution)
    raw = write_xml(records, schema_path)
    return raw, _dedupe([*snapshot.warnings, *mapper_warnings])
