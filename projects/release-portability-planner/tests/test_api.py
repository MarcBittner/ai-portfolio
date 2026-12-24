"""The page's calls, the model's failures, and the overlays built by the real kustomize."""
import io
import json
import shutil
import subprocess
import zipfile

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient

from portability import ai
from portability.checks import check
from portability.load import BadInput, load_release, load_sites
from portability.main import app

client = TestClient(app)


@pytest.fixture
def ask():
    return client.get("/api/sample").json()


def post(ask, path="plan", **change):
    return client.post(f"/api/{path}", json={**ask, **change})


def question(ask, site, subject):
    s = next(s for s in post(ask).json()["sites"] if s["name"] == site)
    return {"site": site, "finding": next(f["key"] for f in s["findings"] if f["subject"] == subject)}


def test_guided_path(ask):
    first = post(ask).json()
    assert (len(first["chosen"]), first["days_used"], len(first["opened"])) == (7, 6.5, 5)
    assert (first["common_first"]["days"], len(first["common_first"]["opened"])) == (9.5, 3)
    q = question(ask, "National Archive", "exports")
    got = post(ask, "propose", **q).json()
    assert got["ok"] and got["source"] == "recipe" and got["note"] == "No model is connected."
    ok = [{**q, "patches": got["patches"], "by": got["by"]}]
    step = post(ask, approvals=ok).json()["next"]
    assert (step["days"], step["opens"]) == (12.5, ["Meridian Bank"])
    step = post(ask, days=12.5, approvals=ok).json()["next"]
    assert (step["days"], step["opens"]) == (15.5, ["National Archive"])
    assert "National Archive" in post(ask, days=15.5, approvals=ok).json()["opened"]
    assert "National Archive" not in post(ask, days=15.5).json()["opened"]


@pytest.fixture
def bank(ask):
    q = question(ask, "National Archive", "exports")
    site = next(s for s in load_sites(ask["sites"]) if s.name == q["site"])
    docs = load_release(ask["release"])
    return docs, site, next(f for f in check(docs, site) if f.key == q["finding"])


def test_good_answer_of_the_model_is_used_and_named(ask, bank):
    good = post(ask, "propose", **question(ask, "National Archive", "exports")).json()["patches"]
    got = ai.propose(*bank, chat=lambda _: (f"Here you are:\n```json\n{json.dumps(good)}\n```", "Test model"))
    assert (got["source"], got["by"], got["ok"]) == ("model", "Test model", True)


SCALE_DOWN = [{"target": {"kind": "Deployment", "name": "export-worker"},
               "ops": [{"op": "replace", "path": "/spec/replicas", "value": 0}]}]


@pytest.mark.parametrize("answer", ["", "no idea", "[1, 2]", "[]", json.dumps(SCALE_DOWN)])
def test_bad_answer_of_the_model_is_replaced_and_the_reason_shown(bank, answer):
    got = ai.propose(*bank, chat=lambda _: (answer, "Test model"))
    assert got["source"] == "recipe" and got["ok"]
    assert got["note"].startswith("The model's patch was refused.")


@pytest.mark.parametrize("url", ["http://127.0.0.1:9", "not an address"])
def test_dead_gateway_falls_back(bank, monkeypatch, url):
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    got = ai.propose(*bank)
    assert got["source"] == "recipe" and got["note"] == "The model did not answer."


def test_gateway_answers_that_are_not_an_answer(bank, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    for body in ({}, [], {"choices": []}, {"x_tier": "offline"}):
        reply = httpx.Response(200, json=body, request=httpx.Request("POST", "http://gateway"))
        monkeypatch.setattr(httpx, "post", lambda *a, _r=reply, **k: _r)
        assert ai.propose(*bank)["source"] == "recipe"


def unzip(got):
    assert got.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(got.content))
    return {n: z.read(n).decode() for n in z.namelist()}


def everything(ask):
    ok = []
    for site, subject in (("National Archive", "exports"), ("Kestrel Defence", "MODEL_URL")):
        q = question(ask, site, subject)
        got = post(ask, "propose", **q).json()
        ok.append({**q, "patches": got["patches"], "by": got["by"]})
    return {"days": 100, "approvals": ok}


def test_download_is_private_and_carries_the_change_record(ask):
    got = post(ask, "overlays", **everything(ask))
    assert got.headers["cache-control"] == "private, no-store"
    parts = unzip(got)
    record = json.loads(parts["change-record.json"])
    assert len(record["sites"]) == 9 and all(s["blockers_after"] == 0 for s in record["sites"])
    assert {a["patch_written_by"] for a in record["approved_by_a_person"]} == {"fixed recipe"}


KUSTOMIZE = [shutil.which("kustomize"), "build"] if shutil.which("kustomize") else (
    [shutil.which("kubectl"), "kustomize"] if shutil.which("kubectl") else None)


@pytest.mark.skipif(not KUSTOMIZE, reason="needs kustomize or kubectl")
def test_real_kustomize_builds_every_overlay_and_no_blocker_is_left(ask, tmp_path):
    for name, text in unzip(post(ask, "overlays", **everything(ask))).items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    for site in load_sites(ask["sites"]):
        where = tmp_path / "sites" / site.name.lower().replace(" ", "-")
        built = subprocess.run([*KUSTOMIZE, str(where)], capture_output=True, text=True)
        assert built.returncode == 0, built.stderr
        docs = [d for d in yaml.safe_load_all(built.stdout) if d]
        assert check(docs, site) == [], site.name


def test_overlay_of_one_site_can_be_read(ask):
    got = post(ask, "overlay-text", site="Shared cloud EU").json()
    assert got["path"] == "sites/shared-cloud-eu/kustomization.yaml"
    assert "value: eu-central-1" in got["text"]
    assert post(ask, "overlay-text", site="Meridian Bank").status_code == 409


def test_no_overlay_when_nothing_opens(ask):
    sites = ask["sites"].split("- name: Shared cloud EU")[1]
    assert post(ask, "overlays", sites="- name: EU" + sites, days=0).status_code == 409


@pytest.mark.parametrize(("change", "says"), [
    ({"release": ""}, "empty"),
    ({"release": "a: [1"}, "not valid YAML"),
    ({"release": "kind: X"}, "Resource 1 needs"),
    ({"release": "a: &x [1]\nb: *x"}, "aliases"),
    ({"release": "apiVersion: apps/v1\nkind: Deployment\nmetadata: {name: x}\nspec: {template: 3}"}, "pod template"),
    ({"release": "[" * 5000}, "YAML"),
    ({"sites": "name: x"}, "must be a list"),
    ({"sites": "- {name: x, kubernetes: 1.30}"}, "in quotes"),
    ({"sites": "- {name: x, kubernetes: '1.30', colour: red}"}, "not a known setting"),
    ({"days": -1}, "greater than"),
    ({"costs": {"magic": 1}}, "not known"),
])
def test_wrong_input_is_explained(ask, change, says):
    got = post(ask, **change)
    assert got.status_code == 422
    assert says in got.json()["errors"][0]


def test_two_site_names_never_share_a_folder():
    from portability.overlays import slug
    names = ["Site A", "Site-A", "site a!", "Ärzte", "Örzte", "a" * 50 + "1", "a" * 50 + "2"]
    assert len({slug(n) for n in names}) == len(names)


def test_huge_input_is_refused(ask):
    assert post(ask, release="x" * 1_100_000).status_code == 413


def test_yaml_dates_stay_text():
    doc = "apiVersion: v1\nkind: ConfigMap\nmetadata: {name: x}\ndata: {day: 2026-01-01}"
    assert load_release(doc)[0]["data"]["day"] == "2026-01-01"
    with pytest.raises(BadInput):
        load_release(doc + "\n---\n" + doc)
