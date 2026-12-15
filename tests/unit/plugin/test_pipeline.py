from pathlib import Path

import xmlschema
from ibis_folio import pipeline
from ibis_folio.client import JsonObject
from ibis_folio.config import FolioConfig

from tests.unit.plugin.folio_builders import INSTITUTION, snapshot

ROOT = Path(__file__).parents[3]
XSD = ROOT / "docs" / "xsd" / "opencost_ibis.xsd"


class FakeClient:
    def get_all(
        self,
        path: str,
        collection_key: str,
        query: str | None = None,
    ) -> tuple[list[JsonObject], list[str]]:
        return [], []


def test__build_module1_xml__collects_maps_and_validates(monkeypatch, tmp_path: Path):
    folio_snapshot = snapshot(warnings=("pagination warning",))
    monkeypatch.setattr(pipeline, "collect", lambda client: folio_snapshot)
    mapping_path = tmp_path / "mapping.yml"
    mapping_path.write_text(
        "publication_type:\n  material_type:\n    book: book\nvat:\n  adjustment_ids: []\n",
        encoding="utf-8",
    )

    raw, warnings = pipeline.build_module1_xml(
        FolioConfig(
            base_url="http://folio.test",
            tenant="diku",
            username="u",
            password="p",
        ),
        client=FakeClient(),
        schema_path=XSD,
        mapping_path=mapping_path,
        institution=INSTITUTION,
    )

    assert warnings == ["pagination warning"]
    assert xmlschema.XMLSchema(str(XSD)).is_valid(raw.decode())
