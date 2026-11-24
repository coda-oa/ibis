from typing import Any, Self

import httpx

from .config import FolioConfig

type JsonObject = dict[str, Any]


class FolioClient:
    def __init__(self, config: FolioConfig, transport: httpx.BaseTransport | None = None):
        self.config = config
        self._client = httpx.Client(
            base_url=config.base_url.rstrip("/"),
            timeout=httpx.Timeout(config.read_timeout, connect=config.connect_timeout),
            transport=transport,
        )
        self.token: str | None = None

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def login(self) -> None:
        response = self._client.post(
            "/authn/login",
            json={"username": self.config.username, "password": self.config.password},
            headers={"x-okapi-tenant": self.config.tenant},
        )
        response.raise_for_status()
        self.token = response.json()["okapiToken"]

    def _headers(self) -> dict[str, str]:
        if self.token is None:
            self.login()
        return {
            "x-okapi-tenant": self.config.tenant,
            "Authorization": f"Bearer {self.token}",
        }

    def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        response = self._client.request(method, path, headers=self._headers(), **kwargs)
        if response.status_code == 401:
            self.login()
            response = self._client.request(method, path, headers=self._headers(), **kwargs)
        response.raise_for_status()
        return response

    def get_all(
        self,
        path: str,
        collection_key: str,
        query: str | None = None,
        page_size: int | None = None,
        sort_by_id: bool = True,
    ) -> tuple[list[JsonObject], list[str]]:
        size = page_size or self.config.page_size
        records: dict[str, JsonObject] = {}
        warnings: list[str] = []
        total = 0
        offset = 0

        while True:
            params: dict[str, str | int] = {"limit": size, "offset": offset}
            if sort_by_id:
                params["sortBy"] = "id asc"
            if query:
                params["query"] = query
            payload = self.request("GET", path, params=params).json()
            total = int(payload.get("totalRecords", 0))
            page = payload.get(collection_key, [])
            for record in page:
                records[record["id"]] = record
            offset += len(page)
            if len(page) < size:
                break

        if len(records) < total:
            warnings.append(f"{path}: collected {len(records)} of {total} records")
        return list(records.values()), warnings
