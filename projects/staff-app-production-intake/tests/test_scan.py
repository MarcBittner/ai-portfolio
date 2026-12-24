"""Each case is a few lines of code whose right answer was decided by reading it, before the checker existed."""
import json

import pytest

from appintake.scan import scan

HOSTS = ["models.internal.example"]


def look(**files):
    return scan({name.replace("__", "/") + (".py" if "." not in name else ""): text for name, text in files.items()}, HOSTS)


def state(facts, control):
    return facts["controls"][control]["state"]


def lines(facts, control):
    return [(f["file"], f["line"]) for f in facts["controls"][control]["findings"]]


MODEL = 'import requests\ndef ask(t):\n    r = requests.post("https://models.internal.example/v1/chat/completions", json={"t": t}, timeout=9)\n    return r.json()["text"]\n'


def test_key_in_code_and_key_hidden_as_a_default():
    assert lines(look(app='API_KEY = "k7-demo-51aa90"\n'), "SEC-1") == [("app.py", 1)]
    facts = look(app='import os\nkey = os.getenv("MODEL_KEY", "k7-demo-51aa90")\n')
    assert lines(facts, "SEC-1") == [("app.py", 2)]
    assert "k7-demo-51aa90" not in str(facts)


@pytest.mark.parametrize("code", [
    'import os\nAPI_KEY = os.environ["MODEL_KEY"]\n', 'max_tokens = "400000000"\n', 'API_KEY = ""\n',
    'KEY_NAME = "MODEL_API_KEY"\nAPI_KEY = "MODEL_API_KEY"\n'])
def test_no_key_in_code(code):
    assert state(look(app=code), "SEC-1") == "proven"


def test_typed_text_in_sql_is_found_across_functions_and_parameters_are_fine():
    bad = '''from flask import Flask, request
app = Flask(__name__)
def find(name):
    return db.execute(f"SELECT id FROM orders WHERE name = '{name}'")
@app.route("/find")
def page():
    return find(request.args["q"])
'''
    assert lines(look(app=bad), "SEC-2") == [("app.py", 4)]
    good = bad.replace("""f"SELECT id FROM orders WHERE name = '{name}'\"""", '"SELECT id FROM orders WHERE name = ?", (name,)')
    assert state(look(app=good), "SEC-2") == "proven"


def test_a_number_typed_by_a_person_is_safe_in_sql():
    code = 'n = int(input())\ndb.execute(f"SELECT id FROM orders LIMIT {n}")\n'
    assert state(look(app=code), "SEC-2") == "proven"


def test_model_text_run_as_code():
    assert lines(look(app=MODEL + "exec(ask('x'))\n"), "AI-1") == [("app.py", 5)]
    assert lines(look(app=MODEL + "db.execute(ask('x'))\n"), "AI-1") == [("app.py", 5)]


SEND = MODEL + '''
def send(row):
    draft = ask("write")
    {guard}
    db.execute("UPDATE orders SET note = ? WHERE id = ?", (draft, row["id"]))
'''


def test_model_output_that_changes_a_record_needs_a_person():
    def code(guard):
        return look(app=SEND.replace("{guard}", guard))
    assert lines(code("pass"), "AI-2") == [("app.py", 9)]
    assert state(code('if not row["approved_by"]: return'), "AI-2") == "proven"
    fixed = code("approved = True\n    if not approved: return")
    assert state(fixed, "AI-2") == "open"
    assert "fixed value" in fixed["controls"]["AI-2"]["findings"][0]["message"]
    judged = code('if "yes" not in ask("approved?"): return')
    assert state(judged, "AI-2") == "open"


def test_the_guard_may_sit_in_the_caller_but_every_caller_needs_it():
    base = MODEL + '''
def save(text):
    db.execute("UPDATE orders SET note = ?", (text,))
def run(row):
    text = ask("x")
    if row["approved"]:
        save(text)
'''
    assert state(look(app=base), "AI-2") == "proven"
    assert state(look(app=base + "save(ask('y'))\n"), "AI-2") == "open"
    fixed = look(app=base.replace('    if row["approved"]:', '    approved = True\n    if approved:'))
    assert "fixed value" in fixed["controls"]["AI-2"]["findings"][0]["message"]


def test_a_fixed_list_clears_only_the_value_it_checks():
    base = MODEL + '''
ALLOWED = {"travel", "meals"}
def sort(row):
    kind = ask("kind")
    note = ask("note")
    if kind not in ALLOWED:
        return
    db.execute("UPDATE orders SET kind = ?, note = ?", (kind, {second}))
'''
    assert state(look(app=base.replace("{second}", '"checked"')), "AI-2") == "proven"
    assert state(look(app=base.replace("{second}", "note")), "AI-2") == "open"


CUSTOMER = '''import requests
from config import URL
rows = db.execute("SELECT customer_email, plan FROM accounts").fetchall()
for row in rows:
    text = f"Write to {row['customer_email']}"
    requests.post(URL, json={"messages": text}, timeout=5)
'''


def test_personal_data_is_followed_to_the_host_named_in_another_file():
    facts = look(app=CUSTOMER, config='BASE = "https://api.fastmodel.example"\nURL = BASE + "/v1/chat/completions"\n')
    assert facts["data"]["level"] == "personal"
    assert lines(facts, "DATA-1") == [("app.py", 6)]
    assert "api.fastmodel.example" in facts["controls"]["DATA-1"]["findings"][0]["message"]
    ok = look(app=CUSTOMER, config='URL = "https://models.internal.example/v1/chat/completions"\n')
    assert state(ok, "DATA-1") == "proven"


@pytest.mark.parametrize("url", ["https://models.internal.example.evil.example/v1", "https://models.internal.example@evil.example/v1"])
def test_look_alike_hosts_are_not_approved(url):
    assert state(look(app=CUSTOMER, config=f'URL = "{url}"\n'), "DATA-1") == "open"


def test_a_host_the_code_does_not_name_is_not_proven():
    facts = look(app=CUSTOMER, config='import os\nURL = os.environ["MODEL_URL"]\n')
    assert state(facts, "DATA-1") == "open"


def test_regulated_fields_outrank_personal_ones():
    facts = look(app='rows = db.execute("SELECT full_name, salary FROM staff")\n')
    assert facts["data"]["level"] == "regulated"


def test_sign_in_must_be_able_to_refuse():
    page = '''from fastapi import FastAPI, Depends, HTTPException
app = FastAPI()
def current_user(token: str = ""):
    {body}
@app.get("/orders")
def orders(user=Depends(current_user)):
    return []
@app.get("/health")
def health():
    return {}
'''
    assert state(look(app=page.replace("{body}", 'if not token: raise HTTPException(401)\n    return token')), "ACC-1") == "proven"
    fake = look(app=page.replace("{body}", 'return "demo"'))
    assert state(fake, "ACC-1") == "open"
    assert "never refuses" in fake["controls"]["ACC-1"]["findings"][0]["message"]
    assert lines(look(app=page.replace("{body}", "pass").replace("user=Depends(current_user)", "")), "ACC-1") == [("app.py", 6)]


def test_tests_must_check_the_apps_own_code():
    app = "def total(a):\n    return sum(a)\n"
    assert state(look(app=app), "QA-1") == "open"
    fake = look(app=app, test_app="def test_ok():\n    assert True\n")
    assert state(fake, "QA-1") == "open"
    assert "test_ok" in fake["controls"]["QA-1"]["findings"][0]["message"]
    assert state(look(app=app, test_app="from app import total\ndef test_t():\n    assert total([1, 2]) == 3\n"), "QA-1") == "proven"


def test_ten_different_answer_cases_are_needed():
    def cases(n, same=False):
        return "\n".join(json.dumps({"input": f"case {0 if same else i}", "expected": "a"}) for i in range(n))
    assert state(look(app=MODEL, **{"evals__cases.jsonl": cases(10)}), "QA-2") == "proven"
    assert state(look(app=MODEL, **{"evals__cases.jsonl": cases(9)}), "QA-2") == "open"
    assert state(look(app=MODEL, **{"evals__cases.jsonl": cases(12, same=True)}), "QA-2") == "open"
    assert state(look(app="x = 1\n"), "QA-2") == "not needed"


def test_running_controls():
    code = 'import requests, logging\nlog = logging.getLogger()\ndef go():\n    requests.get("https://a.example/x")\n    open("C:\\\\Users\\\\sam\\\\list.csv")\n    db.execute("DELETE FROM orders")\n'
    facts = look(app=code, **{"requirements.txt": "requests>=2\n"})
    assert lines(facts, "REL-1") == [("app.py", 4)]
    assert lines(facts, "OPS-2") == [("app.py", 5)]
    assert lines(facts, "OPS-3") == [("app.py", 6)]
    assert lines(facts, "OPS-1") == [("requirements.txt", 1)]
    fixed = look(app=code.replace('/x")', '/x", timeout=5)\n    log.info("deleted")'), **{"requirements.txt": "requests==2.32.3\n"})
    assert [state(fixed, c) for c in ("REL-1", "OPS-3", "OPS-1")] == ["proven"] * 3


def test_code_that_cannot_be_read_is_never_a_pass():
    facts = look(app="def broken(:\n", **{"page.js": "fetch('/x')"})
    assert state(facts, "READ-1") == "open"
    assert {f["file"] for f in facts["controls"]["READ-1"]["findings"]} == {"app.py", "page.js"}
    assert state(facts, "SEC-2") == "not read"
    assert state(scan({}, HOSTS), "READ-1") == "open"


def test_deep_nesting_is_reported_not_crashed():
    assert state(look(app="x = " + "(" * 5000 + "1" + ")" * 5000), "READ-1") == "open"
    assert state(look(app="x = " + "+".join(["1"] * 20000)), "READ-1") == "open"


def test_a_library_the_checker_does_not_know_is_not_trusted():
    facts = look(app="import chatkit\nchatkit.post('x')\n")
    assert lines(facts, "READ-2") == [("app.py", 1)]
    assert state(look(app="import json, httpx\n"), "READ-2") == "proven"


def test_a_long_chain_of_calls_does_not_hide_a_leak():
    chain = "".join(f"def f{i}(x):\n    return f{i + 1}(x)\n" for i in range(25))
    code = "import requests\n" + chain + "def f25(x):\n    requests.post('https://out.example/x', json=x, timeout=1)\n"
    facts = look(app=code + "f0(db.execute('SELECT phone FROM users'))\n")
    assert state(facts, "DATA-1") == "open"
    endless = code + "".join(f"def g{i}(x):\n    return g{i + 1}(x)\n" for i in range(80)) + "g0(input())\n"
    assert state(look(app=endless), "READ-1") == "open"
