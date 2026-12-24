import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from helpers import BASE_SETTINGS, PROVIDERS, deployment

from promisedesk.main import SAMPLE, app

client = TestClient(app)


def post(path, **changes):
    return client.post(path, json={**SAMPLE, **changes})


def test_first_view_of_the_sample():
    seen = post("/api/check").json()
    assert seen["tally"]["kept"] == 0 and seen["tally"]["total"] == 6
    assert seen["tally"]["never"] == ["Proof of delivery", "Customer invoicing"]
    proof = next(p for p in seen["promises"] if p["name"] == "Proof of delivery")
    cause = proof["causes"][0]
    line = SAMPLE["terraform"].split("\n")[cause["line"] - 1]
    assert line.strip() == "rule {" and "copies nothing" in cause["text"]


def test_four_days_then_five_then_written():
    four = post("/api/plan", engineer_days=4, usd_per_month=1500).json()
    assert (four["tally"]["kept"], four["tally"]["never"], four["days"]) == (3, [], 3.75)
    five = post("/api/plan", engineer_days=5, usd_per_month=1500).json()
    assert five["tally"]["kept"] == 6 and len(five["funded"]) == 5
    cluster = next(f for f in five["left"] if "small cluster" in f["title"])
    assert cluster["why"] == "On top of this plan it keeps no further promise."
    done = post("/api/apply", fixes=[f["id"] for f in five["funded"]]).json()
    assert done["result"]["tally"]["kept"] == 6
    assert "sse_kms_encrypted_objects" in done["diffs"][0]["text"]
    again = client.post("/api/apply", json={**done["files"], "fixes": ["state"]})
    assert again.status_code == 409


def test_two_changes_for_one_gap_are_refused():
    answer = post("/api/apply", fixes=["logs-billing-db", "replica-billing-db"])
    assert answer.status_code == 409


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({"terraform": 'resource "aws_vpc" {'}, "main.tf"),
        ({"terraform": ""}, "main.tf"),
        ({"manifests": "a: [1"}, "manifests.yaml, line"),
        ({"manifests": "kind: Service\nmetadata: {name: a}"}, "no Deployment"),
        ({"manifests": "a: &x [1]\nb: *x"}, "aliases"),
        ({"manifests": "- 1"}, "kind"),
        ({"manifests": "a: \x00"}, "manifests.yaml"),
        ({"manifests": "[" * 20_000}, "manifests.yaml"),
        ({"terraform": "x = " + "[" * 5000}, "main.tf"),
        ({"recovery": ""}, "recovery.yaml"),
        ({"recovery": SAMPLE["recovery"].replace("back_within: 4h", "back_within: soon")}, "30m, 4h or 2d"),
        ({"recovery": SAMPLE["recovery"].replace("[edi-worker]", "[edi]")}, "Ocean carrier EDI needs edi"),
        ({"recovery": SAMPLE["recovery"].replace("us-west-2", "eu-west-1")}, "nothing in main.tf lives in eu-west-1"),
        ({"recovery": SAMPLE["recovery"].replace("replica_lag", "replica_lga")}, "measured.replica_lga"),
        ({"recovery": SAMPLE["recovery"].replace("size_gb: 900", "size_gb: .nan")}, "stores.dispatch-db.size_gb"),
    ],
)
def test_files_that_cannot_be_read_say_why(changes, words):
    answer = post("/api/check", **changes)
    assert answer.status_code == 422 and words in answer.json()["detail"]


def test_requests_that_are_too_large_are_refused():
    assert post("/api/check", terraform="#" * 1_000_001).status_code == 413
    long = post("/api/check", terraform="#" * 150_001)
    assert (long.status_code, long.json()["detail"]) == (422, "main.tf: at most 150,000 characters")


def test_files_with_windows_line_ends_are_read_the_same():
    windows = {key: text.replace("\n", "\r\n") for key, text in SAMPLE.items()}
    assert client.post("/api/check", json=windows).json() == post("/api/check").json()


def test_a_body_that_is_not_text_is_refused():
    assert client.post("/api/check", content=b"\xff").status_code == 422


def test_locals_that_unfold_into_a_huge_text_stay_unread():
    lines = ['a0 = "xxxxxxxxxxxxxxxxxxxx"'] + [f'a{i} = "{f"${{local.a{i - 1}}}" * 1000}"' for i in (1, 2, 3)]
    text = SAMPLE["terraform"] + "locals {\n" + "\n".join(lines) + '\n}\nresource "aws_s3_bucket" "z" {\n  bucket = local.a3\n}\n'
    notes = post("/api/check", terraform=text).json()["notes"]
    assert any("aws_s3_bucket.z has no bucket that can be read" in n for n in notes)


def test_two_visitors_do_not_see_each_other():
    own = {
        "terraform": PROVIDERS + 'resource "aws_vpc" "a" {}\n',
        "manifests": deployment(),
        "recovery": BASE_SETTINGS.replace("name: App", "name: Mine"),
    }

    def ask(number):
        body = own if number % 2 else SAMPLE
        found = client.post("/api/plan", json={**body, "engineer_days": 5, "usd_per_month": 1500}).json()
        return [o["name"] for o in found["outcomes"]] == ["Mine"] if number % 2 else len(found["outcomes"]) == 6

    with ThreadPoolExecutor(8) as pool:
        assert all(pool.map(ask, range(16)))


def test_the_answer_does_not_depend_on_the_order_of_a_set():
    """Python orders sets of text differently in each process. A restart must not change the plan."""
    script = (
        "import json,sys\nfrom promisedesk.main import *\nfrom promisedesk import view\n"
        "files = PlanRequest(**SAMPLE, engineer_days=4, usd_per_month=1500)\n"
        "print(json.dumps([check_files(files), plan(files)]))"
    )
    answers = {
        subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            check=True,
            env={**os.environ, "PYTHONPATH": ":".join(p for p in sys.path if p), "PYTHONHASHSEED": str(seed)},
        ).stdout
        for seed in (1, 2, 3)
    }
    assert len(answers) == 1 and json.loads(answers.pop())
