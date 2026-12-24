import io
import re
import threading
import zipfile

import pytest
from fastapi.testclient import TestClient

from staleguide.main import app
from staleguide.report import redline
from staleguide.sample import sample_state, version
from staleguide.word import read_docx, write_docx

client = TestClient(app)


def check(state):
    r = client.post("/api/check", json=state)
    assert r.status_code == 200, r.text
    return r.json()


def upload(url, name, data):
    return client.post(url, files={"file": (name, data)})


def all_verdicts(result):
    return [s["verdict"] for d in result["documents"] for b in d["blocks"]
            for s in b["sentences"]]


def test_exported_solutions_give_the_same_answer_as_the_loaded_sample():
    state = client.get("/api/sample").json()
    loaded = all_verdicts(check(state))
    for v in state["versions"]:
        data = client.get(f"/api/sample/solution-{v['label']}.zip").content
        opened = upload("/api/solution", "export.zip", data).json()
        assert opened["version"] == v["label"]
        v["files"] = opened["files"]
    assert all_verdicts(check(state)) == loaded
    assert loaded.count("false") == 17 and loaded.count("hold") == 4


def test_word_guide_reads_back_as_the_text_it_was_made_from():
    data = client.get("/api/sample/requester-guide.docx").content
    r = upload("/api/document", "requester-guide.docx", data).json()
    assert r["title"] == "Requester Guide"
    want = next(d for d in sample_state()["documents"] if d["id"] == "requester-guide")["text"]
    squeeze = [line for line in want.split("\n") if line]
    assert [line for line in r["text"].split("\n") if line] == squeeze


def test_redline_keeps_both_wordings_as_tracked_changes():
    before = "## Steps\n\n1. Pick a **Vendor**.\n2. Select **Submit**.\n"
    after = ("## Steps\n\n1. Pick a **Vendor**.\n2. Complete **Funding source**.\n"
             "3. Select **Send for approval**.\n")
    data = write_docx("Guide", redline(before, after), "2027-01-19")
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    assert "".join(re.findall(r"<w:delText[^>]*>([^<]*)", xml)) == "Submit."
    kept = [re.sub(r"<w:del .*?</w:del>", "", p) for p in re.findall(r"<w:p>.*?</w:p>", xml)]
    assert ["".join(re.findall(r"<w:t [^>]*>([^<]*)", p)) for p in kept] == [
        "Steps", "Pick a Vendor.", "Complete Funding source.", "Select Send for approval."]
    assert read_docx("x.docx", data).strip().split("\n")[-1] == "3. Select **Send for approval**."


def test_approval_is_refused_with_the_reasons_and_given_once_they_are_gone():
    state = sample_state("1.8")
    body = {"state": state, "document_id": "administrator-guide"}
    r = client.post("/api/approve", json=body)
    assert r.status_code == 409 and "3 sentences state a wrong" in r.json()["detail"]
    for _ in range(3):
        doc = next(d for d in check(state)["documents"] if d["id"] == "administrator-guide")
        s = next(s for b in doc["blocks"] for s in b["sentences"] if s["suggestion"])
        mine = next(d for d in state["documents"] if d["id"] == "administrator-guide")
        mine["text"] = mine["text"][: s["start"]] + s["suggestion"] + mine["text"][s["end"]:]
    r = client.post("/api/approve", json=body)
    assert r.status_code == 200 and r.json()["version"] == "1.8"


def test_release_note_never_states_a_disputed_value():
    state = sample_state("1.8")
    note = client.post("/api/release-note", json=state).json()["text"]
    assert "$15,000" not in note and "on hold until the developer confirms" in note
    state["versions"].append(version("1.8.1"))
    state["as_of"] = "2027-01-21"
    note = client.post("/api/release-note", json=state).json()["text"]
    assert "$15,000" in note and "on hold" not in note
    assert "Requesters can no longer delete purchase requests." in note


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("x.zip", b"PK\x03\x04 broken"),
        ("x.pdf", b"%PDF"),
        ("x.zip", b""),
        ("flow.zip", b"PK\x05\x06" + b"\0" * 18),
    ],
)
def test_bad_uploads_are_refused_with_a_reason(name, data):
    for url in ("/api/solution", "/api/document"):
        r = upload(url, name, data)
        assert r.status_code == 422 and r.json()["detail"]


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("Workflows/F.json", "{"),
        ("Workflows/F.json", "[]"),
        ("Workflows/F.json", '{"actions": {"A": 3}}'),
        ("Workflows/F.json", '{"actions": {"A": {"inputs": "x", "type": "If", "actions": "x"}}}'),
        ("Workflows/F.json", '{"actions": ' + '{"A": {"actions": ' * 500 + "{}" + "}}" * 500 + "}"),
        ("Roles/R.xml", '<!DOCTYPE x [<!ENTITY a "b">]><Role name="R"/>'),
        ("Roles/R.xml", "<Role"),
        ("New Request.pa.yaml", "a: &x [1]\nb: *x\n"),
        ("New Request.pa.yaml", "[" * 5000),
        ("New Request.pa.yaml", "- just\n- a list\n"),
        ("New Request.pa.yaml", "Screens: \x00"),
    ],
)
def test_a_damaged_source_file_is_named_and_nothing_is_judged(name, text):
    state = sample_state("1.8")
    state["versions"][-1]["files"][name] = text
    r = client.post("/api/check", json=state)
    assert r.status_code == 422
    assert name in r.json()["detail"]


def test_two_visitors_at_once_do_not_see_each_other():
    out = {}

    def visit(live):
        out[live] = [all_verdicts(check(sample_state(live))) for _ in range(4)]

    threads = [threading.Thread(target=visit, args=(v,)) for v in ("1.8", "1.8.1")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert all(runs == [runs[0]] * 4 for runs in out.values())
    assert [out[v][0].count("false") for v in ("1.8", "1.8.1")] == [17, 21]


def test_the_state_is_checked_before_it_is_used():
    state = sample_state("1.8")
    state["versions"][1]["label"] = "1.7"
    r = client.post("/api/check", json=state)
    assert r.status_code == 422 and r.json()["detail"] == "Two versions have the same label."
    state = sample_state("1.8")
    state["signoffs"] = {"x": "ok"}
    assert client.post("/api/check", json=state).status_code == 422
    assert client.post("/api/check", content=b"x" * 9_000_001).status_code == 413


def test_an_app_without_readable_source_is_refused_not_skipped():
    app_file, export = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(app_file, "w") as z:
        z.writestr("Properties.json", "{}")
    with zipfile.ZipFile(export, "w") as z:
        z.writestr("CanvasApps/old.msapp", app_file.getvalue())
        z.writestr("Workflows/F.json", '{"actions": {}}')
    r = upload("/api/solution", "export.zip", export.getvalue())
    assert r.status_code == 422 and "old.msapp" in r.json()["detail"]


@pytest.mark.parametrize("path", [
    "/api/sample/solution-1.7.zip", "/api/sample/solution-1.8.zip",
    "/api/sample/requester-guide.docx", "/api/sample", "/api/sample/solution-9.zip"])
def test_shared_caches_keep_nothing_the_server_makes(path):
    assert client.get(path).headers["cache-control"] == "private, no-store"


def test_made_word_files_are_not_cached_either():
    r = client.post("/api/release-note.docx", json=sample_state("1.8"))
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize(("change", "said"), [
    ({"as_of": "9999-12-31"}, "Use a date between 2000 and 2100."),
    ({"as_of": "x"}, "Use a date between 2000 and 2100."),
    ({"documents": sample_state()["documents"][:1] * 31}, "At most 30 guides at a time."),
    ({"standard": 101}, "The accuracy standard is a number from 0 to 100."),
])
def test_wrong_input_is_refused_in_plain_words(change, said):
    r = client.post("/api/check", json=sample_state("1.8") | change)
    assert r.status_code == 422 and r.json()["detail"] == said


def test_an_approval_date_far_in_the_future_is_refused():
    state = sample_state("1.8")
    state["versions"][-1]["approved_on"] = "9999-12-30"
    assert client.post("/api/check", json=state).status_code == 422
