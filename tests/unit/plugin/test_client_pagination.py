import httpx
from ibis_folio.client import FolioClient

from tests.unit.plugin.helpers import (
    LOGIN_PATH,
    assert_login_request,
    folio_config,
    json_response,
    login_response,
)

ORDER_LINES_PATH = "/orders/order-lines"
ORDER_LINES_KEY = "poLines"
TOTAL_RECORDS_KEY = "totalRecords"


def test__request__unauthorized__relogins_and_retries_once():
    # Arrange
    config = folio_config()
    responses = [httpx.Response(401), json_response({"ok": True})]
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.url.path == LOGIN_PATH:
            assert_login_request(request, config)
            return login_response("fresh")
        return responses.pop(0)

    client = FolioClient(config, transport=httpx.MockTransport(handler))

    # Act
    response = client.request("GET", ORDER_LINES_PATH)

    # Assert
    assert response.json() == {"ok": True}
    assert calls == [
        ("POST", LOGIN_PATH),
        ("GET", ORDER_LINES_PATH),
        ("POST", LOGIN_PATH),
        ("GET", ORDER_LINES_PATH),
    ]


def test__get_all__pages_dedupes_and_warns_on_missing_records():
    # Arrange
    config = folio_config(page_size=2)
    pages = {
        0: [{"id": "a"}, {"id": "b"}],
        2: [{"id": "b"}, {"id": "c"}],
        4: [{"id": "d"}],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == LOGIN_PATH:
            assert_login_request(request, config)
            return login_response("t")
        offset = int(request.url.params["offset"])
        return json_response({TOTAL_RECORDS_KEY: 10, ORDER_LINES_KEY: pages[offset]})

    client = FolioClient(config, transport=httpx.MockTransport(handler))

    # Act
    records, warnings = client.get_all(ORDER_LINES_PATH, ORDER_LINES_KEY)

    # Assert
    assert [record["id"] for record in records] == ["a", "b", "c", "d"]
    assert warnings == [f"{ORDER_LINES_PATH}: collected 4 of 10 records"]
