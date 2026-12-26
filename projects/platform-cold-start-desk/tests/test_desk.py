import copy
import json
import re
import time

import pytest
from fastapi.testclient import TestClient

from coldstart.main import app
from coldstart.staff import Person, Project, staff

api = TestClient(app, raise_server_exceptions=False)
SAMPLE = api.get("/api/sample").json()


def ask(**change):
    r = api.post("/api/plan", json=copy.deepcopy(SAMPLE) | change)
    assert r.status_code == 200, r.text
    return r.json()


def ids(plan):
    return [f["id"] for f in plan["fixes"]]


def test_the_sample_today():
    a = ask()
    assert (a["back_now"], len(a["workloads"]), a["loops_now"]) == (3, 15, 3)
    assert [x["members"] for x in a["loops"]] == [
        ["security/image-signature-check", "registry/image-registry"], ["egress/egress-gateway"], ["secrets/secret-store", "discovery/service-discovery"]]
    lines = SAMPLE["files"].splitlines()
    assert all(link["text"] in lines[link["line"] - 1] for x in a["loops"] for link in x["links"])


def test_the_advice_opens_all_loops_and_the_changed_files_say_the_same():
    a = ask(chosen=ids(ask()["advice"]))
    assert (a["back_after"], a["mine"]["loops"], a["checked"]) == (15, 0, True)
    assert a["mine"]["minutes"] == 6.7
    again = ask(files=a["files"])
    assert {k: v["ready"] for k, v in again["now"].items()} == {k: v["ready"] for k, v in a["after"].items()}
    assert again["advice"] is None and again["loops_now"] == 0


def test_moving_the_registry_image_outside_alone_shows_the_next_loop():
    hook = "images.signature-check.internal"
    obvious = [f"exempt|{hook}|security", f"exempt|{hook}|registry", "move|registry/image-registry|registry.platform.internal",
               "direct|quay.io|", "nowait|secrets/secret-store|wait-for-discovery"]
    a = ask(chosen=obvious)
    # The moved image now leaves through the egress gateway, whose own pod waits for the checker, whose image waits for the registry.
    assert [x["members"] for x in a["loops"]] == [["egress/egress-gateway", "security/image-signature-check", "registry/image-registry"]]
    assert ask(chosen=[*obvious, f"exempt|{hook}|egress"])["back_after"] == 15


def test_the_people_change_the_advice():
    a = ask()["advice"]["staff"]
    assert (a["held"], a["paused"], a["cost"]) == (["Second cloud"], ["GPU node repair"], 30000)
    assert "B, Toronto" not in a["who"].values()
    b = ask(max_nights=4)["advice"]["staff"]
    assert (b["paused"], b["cost"]) == (["Own host image"], 15000)
    projects = copy.deepcopy(SAMPLE["projects"])
    projects[0]["copies"] = False
    c = ask(projects=projects)["advice"]["staff"]
    assert (c["held"], c["cost"]) == ([], 67000)


def test_the_cheap_way_out_is_offered_only_as_a_choice():
    a = ask()
    assert "ignore" not in {f["kind"] for f in a["advice"]["fixes"]}
    assert (a["advice"]["days"], a["loosened"]["days"], a["loosened"]["staff"]["cost"]) == (7, 4.5, 0)
    fixes = copy.deepcopy(SAMPLE["fixes"])
    fixes["ignore"]["allowed"] = True
    assert ask(fixes=fixes)["advice"]["days"] == 4.5


def test_a_call_marked_as_needed_brings_one_more_change():
    link = "security/image-signature-check>secrets/secret-store"
    assert link in {x["id"] for x in ask()["asks"]}
    a = ask(hard=[link])
    assert a["loops_now"] == 2 and a["advice"]["days"] == 8


def test_no_way_out_says_which_loop_stays():
    a = ask(boot_host="")
    assert a["advice"] is None
    assert [x["members"] for x in a["blocked"]] == [["registry/image-registry"]]


def test_choices_that_no_longer_fit_the_files_are_dropped():
    assert ask(chosen=["move|gone/app|quay.io", "exempt|other|a", "nowait|shop/orders|x", "secret|shop/orders|x"])["chosen"] == []
    assert ask(chosen=["ignore|images.signature-check.internal|", "exempt|images.signature-check.internal|security"])["chosen"] == ["ignore|images.signature-check.internal|"]


@pytest.mark.parametrize("change", [
    {"files": "a: [1"}, {"files": "x: 1"}, {"files": "kind: Deployment"}, {"seconds": "a/b"}, {"seconds": "a/b,-1"}, {"seconds": "a/b,nan"},
    {"chosen": ["drop|table"]}, {"people": [SAMPLE["people"][0]] * 2}, {"fixes": {}}, {"boot_host": "x y"}, {"target_minutes": 0}, {"max_nights": "x"},
    {"files": "kind: Deployment\nmetadata: 3\nspec: [1]"}, {"files": "- a\n- b"}, {"files": "\x00"},
])
def test_wrong_input_gets_a_sentence_and_no_crash(change):
    r = api.post("/api/plan", json=copy.deepcopy(SAMPLE) | change)
    assert r.status_code == 422, r.text
    assert len(r.json()["error"]) > 15


@pytest.mark.parametrize(("change", "says"), [
    ({"max_nights": 99}, "Paged nights allowed: enter a whole number from 0 to 7."),
    ({"target_minutes": 0}, "All back within: enter a number of minutes from 1 to 1440."),
    ({"people": [SAMPLE["people"][0], SAMPLE["people"][1] | {"free": 50}]}, "Team, row 2, free days: enter a number from 0 to 7."),
    ({"projects": [SAMPLE["projects"][0] | {"week_cost": -5}]}, "Projects, row 1, cost: enter a number from 0 to 1,000,000,000."),
    ({"fixes": SAMPLE["fixes"] | {"move": {"days": 99, "allowed": True}}}, "Days for a kind of change: enter a number from 0.5 to 30."),
    ({"boot_host": "https://boot.example/"}, "Outside registry: write the host name alone, such as boot.example.net."),
    ({"files": "a" * 400_001}, "The manifests are too long. This demo takes 400 KB."),
])
def test_a_wrong_number_is_named_the_way_the_page_names_it(change, says):
    r = api.post("/api/plan", json=copy.deepcopy(SAMPLE) | change)
    assert (r.status_code, r.json()["error"]) == (422, says)


ODD = """kind: Deployment
metadata: {name: x, labels: 3}
spec: {template: {metadata: {labels: [a]}, spec: {initContainers: x, tolerations: {}, volumes: [3, {csi: 4}], containers: [3, {image: [1], env: 5, args: {a: 1}, resources: 4}]}}}
---
kind: ValidatingWebhookConfiguration
metadata: {name: h}
webhooks: [3, {name: z, rules: [4, {operations: x, resources: 3}], namespaceSelector: 4, clientConfig: {service: 3}}]
---
kind: Service
metadata: {name: s, annotations: 4}
spec: {selector: {a: }}
"""


def test_odd_shapes_do_not_crash():
    assert api.post("/api/plan", json=SAMPLE | {"files": ODD}).status_code in (200, 422)


def test_pages_and_limits():
    assert api.get("/health").json() == {"ok": True}
    assert api.get("/api/none").status_code == 404
    assert api.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert api.post("/api/plan", content=b"x" * 900_001).status_code == 413
    assert api.post("/api/plan", content=json.dumps(SAMPLE | {"files": "a" * 400_001})).status_code == 422


A = Person("a", ("egress",), 1, 0, "p", 3)
B = Person("b", ("egress",), 0, 5, "", 0)


def test_staff_by_hand():
    p = [Project("p", 100, False), Project("q", 1, False)]
    assert staff([("1", "egress", 1)], [A, B], p, 2)["paused"] == []
    two = staff([("1", "egress", 1), ("2", "egress", 2)], [A, B], p, 2)
    assert (two["paused"], two["cost"], two["spare"]) == (["p"], 100, {"a": 1})
    assert staff([("1", "egress", 5)], [A, B], p, 2)["why_not"].endswith("do not have that. b rest after too many pages.")
    assert staff([("1", "secrets", 1)], [A], p, 2)["why_not"] == "Nobody on the team knows secrets."
    assert "paged" in staff([("1", "egress", 1)], [B], p, 2)["why_not"]
    # A project that copies the files waits anyway, so it costs nothing extra.
    held = staff([("1", "egress", 4)], [A], [Project("p", 100, True)], 2)
    assert (held["held"], held["paused"], held["cost"]) == (["p"], [], 0)
    assert staff([], [A], [Project("p", 100, True)], 2)["held"] == []


def test_a_large_platform_still_gets_an_answer_in_time():
    parts = []
    for i in range(5):
        t = SAMPLE["files"]
        for n in ("egress", "security", "registry", "secrets", "discovery", "routing", "shop", "ml"):
            t = re.sub(rf"(namespace: |  name: ){n}$", rf"\g<1>{n}{i}", t, flags=re.MULTILINE).replace(f".{n}.svc", f".{n}{i}.svc")
        t = t.replace("namespace: kube-system", f"namespace: ks{i}" if i else "namespace: kube-system")
        parts.append(t.replace("registry.platform", f"registry{i}.platform").replace("egress.platform", f"egress{i}.platform"))
    began = time.monotonic()
    a = ask(files="---\n".join(parts))
    assert time.monotonic() - began < 20
    assert (len(a["workloads"]), a["cut"]) == (75, True)
    assert ask(files="---\n".join(parts), chosen=ids(a["advice"]))["back_after"] == 75
