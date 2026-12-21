import os
import uuid
from typing import Any

import httpx

type JsonObject = dict[str, Any]


def base_url() -> str:
    return os.environ["FOLIO_TEST_BASE_URL"].rstrip("/")


def tenant() -> str:
    return os.environ["FOLIO_TEST_TENANT"]


def credentials() -> tuple[str, str]:
    return (
        os.environ["FOLIO_TEST_USERNAME"],
        os.environ["FOLIO_TEST_PASSWORD"],
    )


class FolioApi:
    def __init__(self) -> None:
        self.client = httpx.Client(base_url=base_url(), timeout=60.0)
        response = self.client.post(
            "/authn/login",
            json={"username": credentials()[0], "password": credentials()[1]},
            headers={"x-okapi-tenant": tenant()},
        )
        response.raise_for_status()
        self.token = response.json()["okapiToken"]

    def headers(self) -> dict[str, str]:
        return {
            "x-okapi-tenant": tenant(),
            "Authorization": f"Bearer {self.token}",
        }

    def get(self, path: str, **params: str | int) -> JsonObject:
        response = self.client.get(
            path,
            params=params,
            headers=self.headers(),
        )
        response.raise_for_status()
        return response.json()

    def post(self, path: str, payload: JsonObject) -> JsonObject:
        response = self.client.post(
            path,
            json=payload,
            headers=self.headers(),
        )
        response.raise_for_status()
        return response.json() if response.content else {}

    def put(self, path: str, payload: JsonObject) -> JsonObject:
        response = self.client.put(
            path,
            json=payload,
            headers=self.headers(),
        )
        response.raise_for_status()
        return response.json() if response.content else {}

    def close(self) -> None:
        self.client.close()


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"
