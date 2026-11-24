import pytest
from ibis_opencost.model import Institution
from ibis_opencost.vocab import InstitutionNameType


def test__institution__blank_name__raises():
    with pytest.raises(ValueError, match="institution name"):
        Institution(name="  ", name_type=InstitutionNameType.FULL)
