import pytest

pytestmark = pytest.mark.django_db


def test_runtime_model_gets_a_real_table_and_validates(api):
    body = {"name": "circuit", "fields": {"provider": "text", "commit_mbps": "integer", "peer": "ip"}}
    made = api.post("/api/plugins/customobjects/types/", body, format="json")
    assert made.status_code == 201 and made.data["table"].startswith("co_")
    url = "/api/plugins/customobjects/objects/circuit/"
    assert api.post(url, {"provider": "Transit A", "commit_mbps": 1000, "peer": "192.0.2.1"}, format="json").status_code == 201
    assert api.post(url, {"peer": "not-an-ip"}, format="json").status_code == 400
    assert api.post(url, {"nope": 1}, format="json").status_code == 409
    assert [r["provider"] for r in api.get(url).data] == ["Transit A"]


@pytest.mark.parametrize("fields", [{"id": "text"}, {"a b": "text"}, {"x__y": "text"}, {"ok": "blob"}, {}])
def test_unsafe_field_definitions_are_refused(api, fields):
    assert api.post("/api/plugins/customobjects/types/", {"name": "bad", "fields": fields}, format="json").status_code == 409
