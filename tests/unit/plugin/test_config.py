from ibis_folio.config import FolioConfig


def test__config__repr__does_not_expose_password():
    config = FolioConfig(
        base_url="http://folio.test",
        tenant="diku",
        username="diku_admin",
        password="top-secret",
    )

    assert "top-secret" not in repr(config)
