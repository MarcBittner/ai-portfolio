import pytest

from screendesk import boot

boot.setup()


@pytest.fixture
def api():
    from rest_framework.test import APIClient

    return APIClient()
