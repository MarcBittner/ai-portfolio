import pytest

from fixhold import samples
from fixhold.service import Request, assess, run_own


def request_for(sample_id, **changes):
    s = samples.get(sample_id)
    settings = s["settings"] | changes.pop("settings", {})
    return Request(**({k: s[k] for k in ("fix", "argo", "git", "previous", "live", "policy")} | changes),
                   settings=settings)


@pytest.fixture
def ask():
    def go(sample_id, **changes):
        out = assess(request_for(sample_id, **changes))
        return out | {"by_id": {p["id"]: p for p in out["plans"]}}
    return go


@pytest.fixture
def run():
    return lambda sample_id, runbook, **changes: run_own(request_for(sample_id, **changes), runbook)
