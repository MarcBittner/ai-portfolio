import re

from fastapi.testclient import TestClient

from claimdesk.api import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_built_page_and_its_scripts_are_served():
    page = client.get("/")
    assert page.status_code == 200
    assert "Docket to claim desk" in page.text
    scripts = re.findall(r'src="(/_next/[^"]+\.js)"', page.text)
    assert scripts
    for path in scripts:
        assert client.get(path).status_code == 200
