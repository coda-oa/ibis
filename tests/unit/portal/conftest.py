import pytest
from config.data.models import PortalSettings

from tests.unit.portal.builders import portal_settings


@pytest.fixture
def home_settings() -> PortalSettings:
    return portal_settings()
