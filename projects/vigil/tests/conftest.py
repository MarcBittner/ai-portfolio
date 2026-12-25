import os
import tempfile

import pytest

os.environ["VIGIL_ADMIN_PASSWORD"] = "password1"
os.environ["VIGIL_DB"] = os.path.join(tempfile.mkdtemp(), "vigil.db")  # one a run


@pytest.fixture(autouse=True)
def no_live_scan(monkeypatch, request):
    """The fleet scan opens every live demo, one after another: over 1,700 requests."""
    from vigil import security

    if request.module.__name__ != "test_security":  # that one brings its own answers
        monkeypatch.setattr(security, "scan_live", lambda _target: [])


@pytest.fixture(scope="session", autouse=True)
def tables():
    from vigil import store

    store.init_db()
