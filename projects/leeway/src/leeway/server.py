import json
import os
import secrets
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from . import ask, build, gate, learn, llm, sample, store, upload
from .mcp_server import create as create_mcp

ARTIFACTS = Path(os.environ.get("LEEWAY_ARTIFACTS", build.ROOT / "artifacts"))
STATE = Path(os.environ.get("LEEWAY_STATE", "/tmp/leeway"))
MAX_SESSIONS = 500


class Condition(BaseModel):
    condition: str = Field(max_length=80)
    holds: bool


class RuleIn(BaseModel):
    type: str
    paths: list[list[Condition]] = Field(max_length=6)


class AskIn(BaseModel):
    type: str
    answer: str = Field(min_length=10, max_length=500)
    pair: int = 0


class DecideIn(BaseModel):
    thread: str
    accept: bool


def excerpt(c: dict) -> dict:
    return {"id": c["id"], "year": c["year"], "approved": c["approve"], "facts": c["facts"][:700], "attrs": c["attrs"]}


def create_app(artifacts: Path = ARTIFACTS) -> FastAPI:
    datasets = store.load(artifacts)
    if not datasets:
        raise RuntimeError(f"no built datasets in {artifacts}; run: leeway build -c adapters/dmhc.yaml")
    stored_path = build.ROOT / "data" / "stored_answers.json"
    stored = json.loads(stored_path.read_text()) if stored_path.exists() else {}
    budget = llm.Budget(STATE / "calls.json")
    loop = ask.Loop(lambda ds, t: datasets[ds].context(t), budget, stored)
    sessions: OrderedDict[str, dict] = OrderedDict()
    lock = threading.Lock()
    upload_slot = threading.Semaphore(2)
    mcp = create_mcp(datasets)
    mcp_app = mcp.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True,
                                      transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))

    @asynccontextmanager
    async def lifespan(_app):
        async with mcp.session_manager.run():
            yield

    app = FastAPI(title="Leeway", lifespan=lifespan)

    def ds(slug: str) -> store.Dataset:
        if slug not in datasets:
            raise HTTPException(404, "unknown dataset")
        return datasets[slug]

    def one_type(d: store.Dataset, name: str) -> dict:
        if name not in d.types:
            raise HTTPException(404, "unknown case type")
        return d.types[name]

    def session(request: Request, response: Response) -> dict:
        sid = request.cookies.get("leeway")
        with lock:
            if sid not in sessions:
                sid = secrets.token_urlsafe(18)
                sessions[sid] = {"id": sid, "accepted": {}, "threads": []}
                while len(sessions) > MAX_SESSIONS:
                    _, old = sessions.popitem(last=False)
                    for t in old["threads"]:
                        loop.forget(t)
                response.set_cookie("leeway", sid, max_age=86400, httponly=True, samesite="lax")
            sessions.move_to_end(sid)
            return sessions[sid]

    def visitor(request: Request) -> str:
        return request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "local")

    @app.get("/health")
    def health():
        return {"ok": True, "datasets": list(datasets), "model_key": llm.configured()}

    @app.get("/api/datasets")
    def listing():
        return [{"slug": s, "name": d.map["name"], "publisher": d.map["publisher"]} for s, d in datasets.items()]

    @app.get("/api/map/{slug}")
    def get_map(slug: str):
        return ds(slug).public_map()

    @app.get("/api/type/{slug}")
    def get_type(slug: str, type: str, request: Request, response: Response):
        d = ds(slug)
        t = one_type(d, type)
        test, train = d.test.get(type, []), d.train.get(type, [])
        covered = [d.cases[i] for i in t["covered_ids"]]
        right = [c for c in covered if c["approve"]]

        def share(rows):
            return {"n": len(rows), "approved": sum(c["approve"] for c in rows)}

        pairs = [{**p, "denied_case": excerpt(d.cases[p["denied"]]), "approved_case": excerpt(d.cases[p["approved"]])} for p in d.pairs.get(type, [])]
        conditions = [{"key": c["key"], "question": c["question"], "quote": c.get("quote"), "case_id": c.get("case_id")} for c in t["criteria"]]
        public = {k: v for k, v in t.items() if k not in ("covered_ids", "errors", "criteria")}
        return {**public, "errors": len(t["errors"]), "criteria": conditions, "error_cases": [excerpt(d.cases[i]) for i in t["errors"][:30]],
                "right_cases": [excerpt(c) for c in right[:5]], "pairs": pairs,
                "facts_bias": {"later_with": share([c for c in test if c["has_facts"]]), "later_without": share([c for c in test if not c["has_facts"]]),
                               "earlier_with": share([c for c in train if c["has_facts"]])},
                "years": [{"year": y, **share([c for c in train + test if c["year"] == y])} for y in sorted({c["year"] for c in train + test if c["year"]})],
                "accepted": session(request, response)["accepted"].get(f"{slug}|{type}")}

    @app.post("/api/rule/{slug}")
    def try_rule(slug: str, body: RuleIn):
        d = ds(slug)
        t = one_type(d, body.type)
        known = {f"{c['key']}={v}" for c in t["criteria"] for v in ("yes", "no")}
        if any(c.condition not in known and not c.condition.startswith("@") for p in body.paths for c in p):
            raise HTTPException(422, "unknown condition")
        test, have, _, target, strict, train_rate, _ = d.context(body.type)
        rule = {"paths": [{"when": [c.model_dump() for c in p]} for p in body.paths]}
        r = gate.judge(rule, test, have, target, strict, train_rate, offer_every=False)
        return {**{k: r[k] for k in ("covered", "right", "precision", "floor", "verdict", "why", "later_cases", "approve_all", "approve_every", "more_cases", "left_out")},
                "errors": len(r["errors"]), "error_cases": [excerpt(d.cases[i]) for i in r["errors"][:8]],
                "rule_text": [[learn.describe(c.model_dump(), t["criteria"]) for c in p] for p in body.paths]}

    @app.post("/api/ask/{slug}")
    def ask_expert(slug: str, body: AskIn, request: Request, response: Response):
        d = ds(slug)
        one_type(d, body.type)
        found = d.pairs.get(body.type, [])
        if not 0 <= body.pair < len(found):
            raise HTTPException(422, "no such pair of cases")
        s = session(request, response)
        p = found[body.pair]
        prompt = (f"Case type: {body.type}\n\nApproved case:\n{d.cases[p['approved']]['facts'][:1500]}\n\n"
                  f"Denied case:\n{d.cases[p['denied']]['facts'][:1500]}\n\n"
                  "Questions already answered for every case:\n" + ("".join(f"- {k}: {q}\n" for k, q in d.labelled(d.types[body.type]).items()) or "(none)\n") +
                  f"\nThe expert's explanation of the difference:\n<<<{body.answer}>>>")
        thread = f"{s['id']}:{secrets.token_hex(6)}"
        try:
            out = loop.start(thread, {"dataset": slug, "type": body.type, "answer": body.answer, "prompt": prompt, "visitor": visitor(request)})
        except llm.Unavailable as ex:
            raise HTTPException(503, f"No live answer: {ex}. No stored answer exists for this case type; try one of the marked examples.") from ex
        s["threads"].append(thread)
        while len(s["threads"]) > 8:
            loop.forget(s["threads"].pop(0))
        return {"thread": thread, "proposal": out["proposal"], "source": out["source"], "replay": out["replay"], "paused": loop.waiting(thread)}

    @app.post("/api/decide")
    def decide(body: DecideIn, request: Request, response: Response):
        s = session(request, response)
        if body.thread not in s["threads"] or not loop.waiting(body.thread):
            raise HTTPException(409, "nothing is waiting for a decision")
        out = loop.decide(body.thread, body.accept)
        if out["decision"] == "accept":
            s["accepted"][f"{out['dataset']}|{out['type']}"] = {"proposal": out["proposal"], "after": out["replay"]["after"], "needs_fresh_cases": True}
        return {"decision": out["decision"], "accepted": s["accepted"]}

    @app.get("/api/session/rules.yaml", response_class=PlainTextResponse)
    def session_rules(request: Request, response: Response):
        import yaml

        return yaml.safe_dump({"accepted_in_this_browser": session(request, response)["accepted"], "only_automatic_action": "approve"}, sort_keys=False)

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        s = session(request, response)
        for t in s["threads"]:
            loop.forget(t)
        s["threads"], s["accepted"] = [], {}
        return {"ok": True}

    @app.get("/api/budget")
    def get_budget():
        return {**budget.state(), "model": llm.MODEL, "provider": llm.PROVIDER, "configured": llm.configured()}

    @app.get("/api/stored/{slug}")
    def stored_answer(slug: str, type: str):
        kept = stored.get(f"{slug}|{type}")
        return {"answer": kept["answer"], "date": kept["date"]} if kept else {}

    async def read_upload(file: UploadFile, choices: str) -> tuple[bytes, dict | None]:
        data = await file.read(upload.MAX_BYTES + 1)
        if not choices:
            return data, None
        try:
            picked = json.loads(choices[:20000])
            if not isinstance(picked, dict):
                raise ValueError
        except ValueError as ex:
            raise HTTPException(422, "The choices sent with the file could not be read.") from ex
        return data, picked

    async def scored(call, *args):
        from starlette.concurrency import run_in_threadpool

        if not upload_slot.acquire(blocking=False):
            raise HTTPException(429, "Two files are being scored. Try again in a few seconds.")
        try:
            return await run_in_threadpool(call, *args)
        except upload.BadFile as ex:
            raise HTTPException(422, str(ex)) from ex
        finally:
            upload_slot.release()

    @app.post("/api/upload/preview")
    async def preview_file(file: UploadFile, choices: str = Form("")):
        data, picked = await read_upload(file, choices)
        return await scored(upload.preview, data, picked)

    @app.post("/api/upload")
    async def own_file(file: UploadFile, target: float = 0.90, choices: str = Form("")):
        data, picked = await read_upload(file, choices)
        result = await scored(upload.analyse, data, min(max(target, 0.5), 0.999), picked)
        m = result["map"]
        m.pop("attributes", None)
        m["types"] = [{**{k: v for k, v in t.items() if k not in ("covered_ids", "errors", "criteria", "rule")}, "errors": len(t["errors"])} for t in m["types"][:60]]
        return result

    @app.get("/api/sample.csv", response_class=PlainTextResponse)
    def sample_csv():
        return PlainTextResponse(sample.warranty_csv(), headers={"content-disposition": 'attachment; filename="generated-warranty-export.csv"'})

    @app.get("/api/files/{slug}/{name}")
    def files(slug: str, name: str):
        d = ds(slug)
        if name not in ("report.html", "rules.yaml", "runbook.md", "evalset.jsonl", "rules.lock"):
            raise HTTPException(404, "unknown file")
        kind = "text/html" if name.endswith("html") else "text/plain"
        return FileResponse(d.dir / name, media_type=f"{kind}; charset=utf-8")

    evidence = build.ROOT / "data" / "dmhc"

    @app.get("/api/checks")
    def checks():
        out = {"cut_audit": json.loads((evidence / "cut_audit.json").read_text())}
        for name, path in (("leak_probe", artifacts / "leak_probe.json"), ("agreement", evidence / "agreement.json"), ("labelling", evidence / "labelling.json")):
            out[name] = json.loads(path.read_text()) if path.exists() else None
        return out

    app.mount("/mcp", mcp_app)
    web = build.ROOT / "web" / "dist"
    if web.exists():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


