from pathlib import Path

from ibis_folio import cli
from ibis_opencost.model import Institution


def test__cli__writes_xml_and_prints_warnings(monkeypatch, tmp_path: Path, capsys):
    expected_mapping_path = tmp_path / "mapping.yml"
    monkeypatch.setenv("FOLIO_BASE_URL", "http://folio.test")
    monkeypatch.setenv("FOLIO_TENANT", "diku")
    monkeypatch.setenv("FOLIO_USERNAME", "u")
    monkeypatch.setenv("FOLIO_PASSWORD", "p")
    monkeypatch.setenv("IBIS_INSTITUTION_NAME", "Example Library")
    monkeypatch.setenv("IBIS_MAPPING_FILE", str(expected_mapping_path))

    def fake_build_module1_xml(
        config, *, mapping_path: Path, institution: Institution
    ) -> tuple[bytes, list[str]]:
        assert institution.name == "Example Library"
        assert mapping_path == expected_mapping_path
        return b"<data/>", ["warning"]

    monkeypatch.setattr(cli, "build_module1_xml", fake_build_module1_xml)
    output = tmp_path / "module1.xml"

    assert cli.main(["--out", str(output)]) == 0
    assert output.read_bytes() == b"<data/>"
    assert "warning" in capsys.readouterr().out
