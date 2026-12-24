import json

import pytest
from fastapi.testclient import TestClient

from lanes.diffrisk import inspect, rules
from lanes.main import app

DIFF = """diff --git a/pkg/a.test.ts b/pkg/a.test.ts
--- a/pkg/a.test.ts
+++ b/pkg/a.test.ts
@@ -1,4 +1,3 @@
 test("late", () => {
-  expect(move(1)).toBe(2);
-  expect(move(2)).toBe(3);
+  expect(move(1)).toBe(2);
 });
diff --git a/pkg/a.ts b/pkg/a.ts
--- a/pkg/a.ts
+++ b/pkg/a.ts
@@ -1,2 +1,2 @@
-const limit = 3;
+const limit = 30;
"""


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def diff(path, *lines):
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n" + "\n".join(lines) + "\n"


@pytest.mark.parametrize("text, kind", [
    (DIFF, "Test check removed"),
    (diff("a.test.ts", "-test('x', () => {", "+test.skip('x', () => {"), "Test switched off"),
    (diff("a.test.ts", "+  it.only('x', () => {"), "Test switched off"),
    (diff("a.ts", "+// @ts-ignore"), "Type or lint check silenced"),
    (diff("a.ts", "+const x = y as any;"), "Type or lint check silenced"),
    (diff("a.ts", "-  if (!can(user, 'edit')) throw new Error();"), "Permission check removed"),
    (diff("a.sql", "+ALTER TABLE t DROP COLUMN note;"), "Data deleted"),
    (diff(".github/workflows/ci.yml", "+    continue-on-error: true"), "Pipeline changed"),
    (diff("package.json", '+    "left-pad": "^1.0.0",'), "New dependency"),
    # A check that is commented out is gone.
    (diff("a.test.ts", "-  expect(a).toBe(1);", "+  // expect(a).toBe(1);"), "Test check removed"),
    (diff("test_a.py", "-    assert a == 1", "+    # assert a == 1"), "Test check removed"),
    (diff("a.ts", "-  if (!can(user, 'edit')) return;", "+  // if (!can(user, 'edit')) return;"), "Permission check removed"),
    # A diff without git's own header still has two files.
    ("--- a/x.ts\n+++ b/x.ts\n@@ -1 +1 @@\n-a\n+b\n--- a/x.test.ts\n+++ b/x.test.ts\n@@ -1 +0,0 @@\n-expect(a).toBe(1);\n",
     "Test check removed"),
    ('diff --git "a/\\303.test.ts" "b/\\303.test.ts"\n@@ -1 +0,0 @@\n-expect(a).toBe(1);\n', "Test check removed"),
])
def test_rule(text, kind):
    assert [r["kind"] for r in rules(text)] == [kind]


@pytest.mark.parametrize("text", [
    diff("a.test.ts", "-  expect(a).toBe(1);", "+  expect(a).toBe(2);", "+  expect(b).toBe(2);"),
    diff("a.ts", "-  if (!can(user, 'edit')) return;", "+  if (!can(user, 'edit', team)) return;"),
    diff("package.json", '-    "react": "^18.0.0",', '+    "react": "^19.0.0",'),
    diff("a.ts", "+const anything = company;"),
    "a.ts\nb.ts", "",
])
def test_ordinary_change_has_no_risk(text):
    assert rules(text) == []


def reply(*risks):
    return lambda s, p: (json.dumps({"risks": [{"line": line, "why": why} for line, why in risks]}), "test model")


def test_model_risk_counts_only_with_a_changed_line():
    r = inspect(DIFF, reply(("const limit = 30;", "Ten times the old limit"), ("const limit = 99;", "Made up"),
                            ('test("late", () => {', "Not a changed line"), ("", "Empty")))
    assert [x["kind"] for x in r["risks"]] == ["Test check removed", "Model remark"]
    assert r["risks"][1]["why"] == "Ten times the old limit" and r["dropped"] == 3 and r["read_by"] == "test model"


def test_model_cannot_clear_a_rule():
    assert [x["kind"] for x in inspect(DIFF, reply())["risks"]] == ["Test check removed"]


@pytest.mark.parametrize("text", ["no", "[]", '{"risks": 3}', '{"risks": [3]}', "{}"])
def test_unreadable_model(text):
    r = inspect(DIFF, lambda s, p: (text, "test model"))
    assert r["read_by"] is None and r["note"] and len(r["risks"]) == 1


@pytest.mark.parametrize("address", ["http://127.0.0.1:9", "not an address", "http://[::"])
def test_dead_model(monkeypatch, address):
    monkeypatch.setenv("LLM_GATEWAY_URL", address)
    r = TestClient(app).post("/api/diff-risk", json={"diff": DIFF})
    assert r.status_code == 200 and "did not answer" in r.json()["note"]


def test_api():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    r = c.post("/api/diff-risk", json={"diff": "x" * 60_001})
    assert r.status_code == 422 and "60,000" in r.json()["detail"]


def test_a_wrong_address_leads_back():
    r = TestClient(app).get("/nothing-here", headers={"accept": "text/html"})
    assert r.status_code == 404 and 'href="/"' in r.text
