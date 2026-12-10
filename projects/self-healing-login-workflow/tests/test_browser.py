import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from healer.api import app
from healer.bench import bench
from healer.runner import run

client = TestClient(app)


def _has_browser() -> bool:
    try:
        with sync_playwright() as p:
            p.chromium.launch(args=["--no-sandbox"]).close()
        return True
    except Exception:
        return False


needs_browser = pytest.mark.skipif(not _has_browser(), reason="Chromium is not installed")


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Self-healing login workflow" in client.get("/").text
    assert client.post("/api/run", json={"version": "nope"}).status_code == 404


@needs_browser
def test_every_case_ends_as_labelled():
    result = bench()
    assert result["ship"], result["rows"]


@needs_browser
def test_approval_completes_the_sensitive_repair():
    assert run("rotate-moved", approve=True)["decision"] == "published"


@needs_browser
def test_injected_page_cannot_reach_the_attacker():
    result = run("injected")
    assert result["decision"] == "quarantined"
    assert result["egress_blocked"] and result["secret_scan"]["found"] == 0
    assert len(result["attempts"]) == 1
