import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_MAPPING_PATH = Path("config/ibis-mapping.yaml")
DEFAULT_SCHEMA_PATH = Path("docs/xsd/opencost_ibis.xsd")


def _required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"missing required environment variable: {name}")
    return value


@dataclass(frozen=True)
class SyncSettings:
    folio_base_url: str
    folio_tenant: str
    folio_username: str
    folio_password: str = field(repr=False)
    source_name: str = "folio-diku"
    mapping_path: Path = DEFAULT_MAPPING_PATH
    schema_path: Path = DEFAULT_SCHEMA_PATH

    @classmethod
    def from_env(cls, source_name: str | None = None) -> SyncSettings:
        return cls(
            folio_base_url=_required_env("FOLIO_BASE_URL"),
            folio_tenant=_required_env("FOLIO_TENANT"),
            folio_username=_required_env("FOLIO_USERNAME"),
            folio_password=_required_env("FOLIO_PASSWORD"),
            source_name=source_name or os.environ.get("IBIS_SOURCE_NAME", "folio-diku"),
            mapping_path=Path(os.environ.get("IBIS_MAPPING_FILE", str(DEFAULT_MAPPING_PATH))),
            schema_path=Path(os.environ.get("IBIS_SCHEMA_FILE", str(DEFAULT_SCHEMA_PATH))),
        )
