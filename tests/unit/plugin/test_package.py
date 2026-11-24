import ibis_folio


def test__plugin_package__import__exposes_version():
    assert ibis_folio.__version__ == "0.1.0"
