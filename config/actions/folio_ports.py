from contextlib import AbstractContextManager
from typing import Protocol

from config.data import models

from .folio_settings import SyncSettings
from .module1_import import ImportResult


class XmlBuilder(Protocol):
    def __call__(self, settings: SyncSettings) -> tuple[bytes, list[str]]: ...


class XmlImporter(Protocol):
    def __call__(
        self,
        raw_xml: str | bytes,
        source: models.Source,
    ) -> ImportResult: ...


class LockFactory(Protocol):
    def __call__(self, source_name: str) -> AbstractContextManager[None]: ...
