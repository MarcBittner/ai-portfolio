from pathlib import Path

STATIC = Path(__file__).parents[1] / "src" / "gpu_console" / "static"


def test_index_page_served(client):
    r = client.get("/")
    assert r.status_code == 200 and 'id="root"' in r.text
