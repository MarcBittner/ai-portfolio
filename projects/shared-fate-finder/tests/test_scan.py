"""Small sources with the expected findings written on their lines: `#! rule` marks a finding, `#?` a call
that cannot be followed. Everything unmarked must stay silent."""

import re

import pytest

from sharedfate.scan.report import scan

HEAD = """
import asyncio, time
import httpx, requests
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
app = FastAPI()
SessionLocal = sessionmaker(create_engine("postgresql://db/app"))
def get_session():
    with SessionLocal() as session:
        yield session
"""

CASES = {
    "blocking call in the handler": {"main.py": HEAD + """
@app.get("/a")
async def a():
    return requests.get("http://x.example", timeout=3).json()  #! blocks-loop
"""},
    "blocking call two functions deep, in another file": {
        "app/__init__.py": "",
        "app/main.py": """
from fastapi import FastAPI
from app.claims import router
app = FastAPI()
app.include_router(router, prefix="/api")
""",
        "app/claims.py": """
from fastapi import APIRouter
from .insurer import check
router = APIRouter(prefix="/claims")
@router.get("/{id}")
async def claim(id: int):
    return check(id)
""",
        "app/insurer.py": """
import requests
def check(id):
    return _ask(f"http://insurer.example/{id}")
def _ask(url):
    return requests.get(url, timeout=5)  #! blocks-loop
"""},
    "the same call through run_in_threadpool": {"main.py": HEAD + """
def ask():
    return requests.get("http://x.example", timeout=3).json()
@app.get("/a")
async def a():
    return await run_in_threadpool(ask)
"""},
    "asyncio.to_thread with a bound method": {"main.py": HEAD + """
class Insurer:
    def ask(self, id):
        return requests.get("http://x.example", timeout=3).json()
insurer = Insurer()
@app.get("/a")
async def a():
    return await asyncio.to_thread(insurer.ask, 1)
"""},
    "async client with no time limit": {"main.py": HEAD + """
client = httpx.AsyncClient(timeout=None)
@app.get("/a")
async def a():
    return (await client.get("http://x.example")).json()  #! no-time-limit
"""},
    "async client with the default limit of the library": {"main.py": HEAD + """
@app.get("/a")
async def a():
    async with httpx.AsyncClient() as client:
        return (await client.get("http://x.example")).json()
"""},
    "a limit around the call instead of on it": {"main.py": HEAD + """
client = httpx.AsyncClient(timeout=None)
@app.get("/a")
async def a():
    return await asyncio.wait_for(client.get("http://x.example"), timeout=2)
@app.get("/a/b")
async def b():
    async with asyncio.timeout(2):
        return await client.get("http://x.example")
"""},
    "requests has no limit unless one is given": {"main.py": HEAD + """
@app.get("/a")
def a():
    return requests.get("http://x.example").json()  #! thread-wait no-time-limit
"""},
    "slow outside call in a def route": {"main.py": HEAD + """
@app.get("/a")
def a():
    return httpx.post("http://x.example", timeout=30).json()  #! thread-wait
"""},
    "slow outside call in a def dependency of an async route": {"main.py": HEAD + """
def flags():
    return httpx.get("http://flags.example", timeout=9).json()  #! thread-wait
@app.get("/a")
async def a(flags=Depends(flags)):
    return flags
"""},
    "session of a dependency open during the call": {"main.py": HEAD + """
@app.get("/a")
def a(session: Session = Depends(get_session)):
    session.execute(text("SELECT 1"))
    return httpx.post("http://bank.example", timeout=9).json()  #! holds-connection thread-wait
"""},
    "session closed before the call": {"main.py": HEAD + """
@app.get("/a")
def a():
    with SessionLocal() as session:
        session.execute(text("SELECT 1"))
    return httpx.post("http://bank.example", timeout=9).json()  #! thread-wait
"""},
    "session committed before the call": {"main.py": HEAD + """
@app.get("/a")
def a(session: Session = Depends(get_session)):
    session.execute(text("SELECT 1"))
    session.commit()
    return httpx.post("http://bank.example", timeout=9).json()  #! thread-wait
"""},
    "session created but not used yet holds nothing": {"main.py": HEAD + """
@app.get("/a")
def a(session: Session = Depends(get_session)):
    answer = httpx.post("http://bank.example", timeout=9).json()  #! thread-wait
    session.execute(text("SELECT 1"))
    return answer
"""},
    "session still open on one branch": {"main.py": HEAD + """
@app.get("/a")
def a(fast: bool, session: Session = Depends(get_session)):
    session.execute(text("SELECT 1"))
    if fast:
        session.commit()
    return httpx.post("http://bank.example", timeout=9).json()  #! holds-connection thread-wait
"""},
    "a branch that returns does not count for the lines after it": {"main.py": HEAD + """
@app.get("/a")
def a(known: bool, session: Session = Depends(get_session)):
    if known:
        session.execute(text("SELECT 1"))
        return 1
    return httpx.post("http://bank.example", timeout=9).json()  #! thread-wait
"""},
    "database query on the event loop": {"main.py": HEAD + """
@app.get("/a")
async def a(session: Session = Depends(get_session)):
    return session.execute(text("SELECT 1")).scalar()  #! blocks-loop
"""},
    "sleep on the event loop, and the harmless one": {"main.py": HEAD + """
@app.get("/a")
async def a():
    await asyncio.sleep(1)
    time.sleep(1)  #! blocks-loop
"""},
    "one outside address used by two areas": {"main.py": HEAD + """
client = httpx.AsyncClient(base_url="http://texts.example", timeout=2)
async def send():
    await client.post("/messages")  #! shared-host
@app.post("/signin")
async def code():
    await send()
@app.post("/booking")
async def book():
    await send()
"""},
    "module picked at run time": {"main.py": HEAD + """
import importlib
@app.get("/a")
async def a(kind: str):
    plugin = importlib.import_module(f"plugins.{kind}")  #?
    return plugin.run()  #?
"""},
    "function picked from a table": {"main.py": HEAD + """
HANDLERS = {"a": time.sleep}
@app.get("/a")
async def a(kind: str):
    return HANDLERS[kind](1)  #?
"""},
    "blocking call inside a project decorator": {"main.py": HEAD + """
import functools
def retry(fn):
    @functools.wraps(fn)
    async def again(*args, **kwargs):
        time.sleep(1)  #! blocks-loop
        return await fn(*args, **kwargs)
    return again
@app.get("/a")
@retry
async def a():
    return 1
"""},
    "async background work blocks as well": {"main.py": HEAD + """
async def later():
    requests.post("http://audit.example", timeout=1)  #! blocks-loop
@app.post("/a")
async def a(tasks: BackgroundTasks):
    tasks.add_task(later)
"""},
    "a call handed to the thread pool of the event loop is still read": {"main.py": HEAD + """
@app.get("/a")
async def a():
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, requests.get, "http://x.example")  #! no-time-limit
"""},
    "a plain generator that is streamed runs in a thread": {"main.py": HEAD + """
from fastapi.responses import StreamingResponse
def pages():
    yield requests.get("http://x.example", timeout=3).content  #! thread-wait
@app.get("/a")
async def a():
    return StreamingResponse(pages())
"""},
    "migration that waits for its lock without a limit": {"main.py": HEAD + """
@app.get("/visits")
def visits(session: Session = Depends(get_session)):
    return session.execute(text("SELECT id FROM visits")).all()
""", "migrations/0002_add.py": """
from alembic import op
def upgrade():
    op.add_column("visits", None)  #! lock-no-limit
""", "migrations/0003_add.py": """
from alembic import op
def upgrade():
    op.execute("SET lock_timeout = '2s'")
    op.execute("ALTER TABLE visits ADD COLUMN x int")
"""},
}


def expected(files, mark):
    found = set()
    for path, text in files.items():
        for number, line in enumerate(text.splitlines(), 1):
            if mark in line:
                for rule in line.split(mark)[1].split() or [""]:
                    found.add((path, number, rule))
    return found


@pytest.mark.parametrize("name", CASES)
def test_findings(name):
    files = CASES[name]
    result = scan(files)
    assert {(f.file, f.line, f.rule) for f in result.findings} == expected(files, "#!")
    assert {(u.file, u.line, "") for u in result.unfollowed} == expected(files, "#?")


def test_there_are_26_cases():
    assert len(CASES) == 26


def test_a_finding_shows_the_chain_of_calls():
    result = scan(CASES["blocking call two functions deep, in another file"])
    (finding,) = result.findings
    assert [(s.file, s.function) for s in finding.chain] == [
        ("app/claims.py", "claim"), ("app/insurer.py", "check"), ("app/insurer.py", "_ask")]
    assert finding.routes == ["GET /api/claims/{id}"]
    assert result.followed == 2 and result.share_followed == 1.0


def test_a_broken_file_is_listed_and_the_rest_is_read():
    files = {**CASES["blocking call in the handler"], "broken.py": "def (:\n"}
    result = scan(files)
    assert [u["file"] for u in result.unreadable] == ["broken.py"]
    assert len(result.findings) == 1


def test_recursion_ends():
    result = scan({"main.py": HEAD + """
def ping(n):
    return pong(n)
def pong(n):
    return ping(n)
@app.get("/a")
async def a():
    return ping(3)
"""})
    assert not result.findings


def test_a_library_nobody_described_is_named():
    result = scan({"main.py": HEAD + """
import carrier_sdk
@app.get("/a")
async def a():
    return carrier_sdk.lookup(1)
"""})
    assert result.unjudged == ["carrier_sdk"]


def test_the_sample_service_has_its_four_faults_and_one_shared_address():
    from sharedfate.sample.source import sample_files

    files = sample_files()
    result = scan(files)
    found = {(f.rule, f.file, f.area) for f in result.findings}
    assert found == {
        ("blocks-loop", "clinic/claims/routes.py", "claims"),
        ("no-time-limit", "clinic/claims/routes.py", "claims"),
        ("thread-wait", "clinic/notes/writer.py", "notes"),
        ("thread-wait", "clinic/payouts/bank.py", "payouts"),
        ("holds-connection", "clinic/payouts/bank.py", "payouts"),
        ("lock-no-limit", "clinic/migrations/m0007_reminder_channel.py", "appointments"),
        ("shared-host", "clinic/texts.py", "appointments"),
    }
    assert len(result.routes) == 21 and not result.unfollowed
    blocked = next(f for f in result.findings if f.rule == "blocks-loop")
    assert re.search(r"requests\.post", files[blocked.file].splitlines()[blocked.line - 1])
