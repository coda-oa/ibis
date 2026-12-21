import pytest

from tests.integration.folio_api import FolioApi

pytestmark = pytest.mark.integration


def test__stack__login_and_read_order_lines():
    api = FolioApi()
    try:
        payload = api.get("/orders/order-lines", limit=1)
        assert "poLines" in payload
    finally:
        api.close()
