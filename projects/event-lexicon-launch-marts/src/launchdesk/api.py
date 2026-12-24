import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import project, rules

app = FastAPI(title="event-lexicon-launch-marts")
WEB = Path(__file__).parent / "web" / "index.html"
# DuckDB connections are not safe to share across threads.
lock = threading.Lock()
lexicon = project.lexicon_seed()
cache: dict[int, object] = {}


class Requirement(BaseModel):
    event_name: str = Field(max_length=60)
    properties: str = Field(max_length=200)
    fires_when: str = Field("", max_length=160)


class Draft(BaseModel):
    sql: str = Field(max_length=4000)


def warehouse(release: int):
    if release not in (1, 2):
        raise HTTPException(422, "release must be 1 or 2")
    if release not in cache:
        cache[release] = project.build(release, lexicon)
    return cache[release]


@app.get("/")
def home():
    return FileResponse(WEB)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/lexicon")
def get_lexicon():
    return lexicon


@app.post("/api/lexicon")
def add_requirement(r: Requirement):
    name = r.event_name.strip()
    props = [p.strip() for p in r.properties.replace("|", ",").split(",") if p.strip()]
    with lock:
        problems = rules.requirement_problems(name, props, [e["event_name"] for e in lexicon])
        if len(lexicon) >= 20:
            problems.append("The demo lexicon is full. Press Reset.")
        if problems:
            raise HTTPException(422, problems)
        lexicon.append({"event_name": name, "surface": "Group sessions", "owner": "Product: Care",
                        "fires_when": r.fires_when.strip() or "To be agreed with Engineering",
                        "required_properties": "|".join(props)})
        cache.clear()
    return lexicon


@app.post("/api/reset")
def reset():
    with lock:
        lexicon[:] = project.lexicon_seed()
        cache.clear()
    return lexicon


@app.get("/api/release/{release}")
def release_view(release: int):
    with lock:
        con = warehouse(release)
        tests = project.run_tests(con)
        failed = sum(not t["passed"] for t in tests)
        report = None
        if not failed:
            report = project.rows(con, "select * from mart_group_launch_by_employer order by eligible desc")
        seats = con.execute("select count(*) from stg_bookings__seats").fetchone()[0]
        signups = con.execute("select count(*) from stg_mixpanel__events where event_name='group_session_signed_up'").fetchone()[0]
        return {"release": release, "findings": rules.event_findings(con, lexicon), "tests": tests,
                "failed": failed, "report": report, "seats": seats, "signup_events": signups}


@app.get("/api/models")
def review():
    with lock:
        con = warehouse(2)
        days = project.rows(con, """
            with s as (select cast(booked_at as date) as day, count(*) as service from stg_bookings__seats group by 1)
            select cast(s.day as varchar) as day, coalesce(l.signups, 0) as old_table, s.service as booking_service
            from s left join legacy_signups l on cast(l.day as date) = s.day order by 1""")
    return {"models": rules.model_review(), "cutover": days}


@app.post("/api/review")
def review_draft(d: Draft):
    return {"notes": rules.draft_review(d.sql)}


@app.get("/api/context", response_class=PlainTextResponse)
def context():
    """Certified definitions generated from schema.yml, for people and AI tools."""
    out = ["# Certified tables"]
    for name, doc in sorted(project.docs().items()):
        if name.startswith(("fct_", "mart_")):
            out.append(f"\n## {name}\n{doc['description']}")
            out += [f"- {c['name']}: {c['description']}" for c in doc["columns"]]
    return "\n".join(out) + "\n"
