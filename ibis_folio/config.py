from dataclasses import dataclass, field


@dataclass(frozen=True)
class FolioConfig:
    base_url: str
    tenant: str
    username: str
    password: str = field(repr=False)
    page_size: int = 100
    connect_timeout: float = 10.0
    read_timeout: float = 30.0
