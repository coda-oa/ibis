from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

import xmlschema

NS = "https://opencost.de"
ROOT = Path(__file__).resolve().parents[2]


def _q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def schema_path() -> Path:
    return ROOT / "docs" / "xsd" / "opencost_ibis.xsd"


@lru_cache(maxsize=1)
def _schema() -> xmlschema.XMLSchema:
    return xmlschema.XMLSchema(str(schema_path()))


def validate(raw_xml: str | bytes) -> list[str]:
    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError as error:
        return [str(error)]
    return [str(error) for error in _schema().iter_errors(root)]


def institution_names(root: ET.Element) -> tuple[str, ...]:
    names: list[str] = []
    for record_tag in ("publication", "contract"):
        for record in root.findall(_q(record_tag)):
            institution = record.find(_q("institution"))
            if institution is None:
                continue
            name = institution.find(_q("name"))
            if name is None:
                continue
            value = name.find(_q("value"))
            if value is not None and value.text and value.text.strip():
                names.append(value.text.strip())
    return tuple(names)
