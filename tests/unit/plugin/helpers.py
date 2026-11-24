import json

import httpx
from ibis_folio.config import FolioConfig

BASE_URL = "http://folio.test"
TENANT = "diku"
PASSWORD = "test-password"
LOGIN_PATH = "/authn/login"


def folio_config(*, username: str = "u", page_size: int = 100) -> FolioConfig:
    return FolioConfig(
        base_url=BASE_URL,
        tenant=TENANT,
        username=username,
        password=PASSWORD,
        page_size=page_size,
    )


def login_response(token: str) -> httpx.Response:
    return httpx.Response(200, json={"okapiToken": token})


def json_response(payload: dict[str, object], *, status_code: int = 200) -> httpx.Response:
    return httpx.Response(status_code, json=payload)


def assert_login_request(request: httpx.Request, config: FolioConfig) -> None:
    assert request.method == "POST"
    assert request.url.path == LOGIN_PATH
    assert request.headers["x-okapi-tenant"] == config.tenant
    assert json.loads(request.read()) == {
        "username": config.username,
        "password": config.password,
    }
