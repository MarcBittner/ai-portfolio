import pytest

from scrapcause.service import Service


@pytest.fixture()
def service(tmp_path):
    return Service(tmp_path)
