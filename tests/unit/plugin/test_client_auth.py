import httpx
from ibis_folio.client import FolioClient

from tests.unit.plugin.helpers import (
    assert_login_request,
    folio_config,
    login_response,
)

TOKEN = "token-1"


def test__login__reads_okapi_token_from_body():
    # Arrange
    config = folio_config(username="diku_admin")

    def handler(request: httpx.Request) -> httpx.Response:
        assert_login_request(request, config)
        return login_response(TOKEN)

    client = FolioClient(config, transport=httpx.MockTransport(handler))

    # Act
    client.login()

    # Assert
    assert client.token == TOKEN
