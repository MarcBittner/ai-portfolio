from fastapi import FastAPI, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from . import gql
from .core import MAPPINGS, Desk, sample, sign

app = FastAPI(title="ERP order cutover desk")
desk = Desk()


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/webhooks/{source}")
async def webhook(source: str, request: Request, x_signature: str | None = Header(default=None)):
    code, body = desk.receive(source, await request.body(), x_signature)
    return JSONResponse(body, status_code=code)


@app.get("/api/orders")
def orders():
    return list(desk.orders.values())


@app.get("/api/orders/{order_id}")
def order(order_id: str):
    o = desk.orders.get(order_id)
    return JSONResponse(o or {"error": "not found"}, status_code=200 if o else 404)


class Query(BaseModel):
    query: str


@app.post("/graphql")
def graphql(q: Query):
    try:
        return {"data": gql.run(q.query, desk.orders)}
    except ValueError as e:
        return JSONResponse({"errors": [{"message": str(e)}]}, status_code=400)


@app.get("/api/state")
def state():
    return {"gates": desk.gates(), "log": desk.log[-40:], "dead_letters": len(desk.dead), "mappings": MAPPINGS, "erp": desk.erp.ledger}


@app.post("/api/replay")
def replay():
    return {"replayed": desk.replay_dead()}


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}


class Scenario(BaseModel):
    name: str


@app.post("/api/scenario")
def scenario(s: Scenario):
    import json

    n = len(desk.log) + 1
    src = "storefront"
    if s.name == "good-order":
        body = json.dumps(sample(src, n)).encode()
        code, res = desk.receive(src, body, sign(body))
    elif s.name == "oms-order":
        body = json.dumps(sample("oms", n)).encode()
        src = "oms"
        code, res = desk.receive(src, body, sign(body))
    elif s.name == "forged":
        body = json.dumps(sample(src, n)).encode()
        code, res = desk.receive(src, body, "sha256=forged")
    elif s.name == "duplicate":
        body = json.dumps(sample(src, 900, event="evt-dup")).encode()
        desk.receive(src, body, sign(body))
        code, res = desk.receive(src, body, sign(body))
    elif s.name == "erp-blip":
        desk.erp.fail_next = 2
        body = json.dumps(sample(src, n)).encode()
        code, res = desk.receive(src, body, sign(body))
    elif s.name == "erp-down":
        desk.erp.fail_next = 3
        body = json.dumps(sample(src, n)).encode()
        code, res = desk.receive(src, body, sign(body))
    elif s.name == "missing-field":
        p = sample(src, n)
        del p["line_items"]
        body = json.dumps(p).encode()
        code, res = desk.receive(src, body, sign(body))
    else:
        return JSONResponse({"error": "unknown scenario"}, status_code=404)
    return {"http": code, "result": res}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


PAGE = """<!doctype html><meta charset=utf-8><title>ERP order cutover desk</title>
<style>body{font:15px system-ui;max-width:980px;margin:24px auto;padding:0 14px;color:#1b2430}h1{font-size:22px}button{margin:3px;padding:7px 11px;border:1px solid #345;border-radius:6px;background:#fff;cursor:pointer}
button:hover{background:#eef3fa}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #dde;padding:5px 8px;text-align:left}.ok{color:#0a7a35;font-weight:600}.no{color:#a33}
pre{background:#f4f6f9;padding:10px;border-radius:6px;overflow:auto;max-height:230px}.go{padding:10px;border-radius:6px;font-weight:700;margin:10px 0}.g1{background:#d9f5e3}.g0{background:#fbe6e6}</style>
<h1>Order-to-ERP cutover desk</h1>
<p>A storefront and an order system send signed webhooks. The desk maps them to one order, posts to the ERP once, retries, parks failures and only reports <b>go-live</b> when each risk has been shown to work. Try the steps in order (about 3 minutes).</p>
<div><b>1. Send traffic</b>
<button onclick=run('good-order')>Valid storefront order</button><button onclick=run('oms-order')>Valid order-system order</button><button onclick=run('missing-field')>Payload missing a mapped field</button></div>
<div><b>2. Break it</b>
<button onclick=run('forged')>Forged signature</button><button onclick=run('duplicate')>Same event delivered twice</button><button onclick=run('erp-blip')>ERP fails twice, then recovers</button><button onclick=run('erp-down')>ERP down for the whole retry budget</button></div>
<div><b>3. Recover</b> <button onclick=replay()>Replay dead letters (ERP is back)</button> <button onclick=rst()>Reset desk</button></div>
<div id=go class="go g0"></div>
<table id=gates></table>
<h3>Last response</h3><pre id=last>-</pre>
<h3>Read API</h3><button onclick=gq()>GraphQL: orders { id status erpRef attempts }</button> <a href=/api/orders target=_blank>REST /api/orders</a>
<pre id=gqo>-</pre>
<h3>Event log</h3><pre id=log></pre>
<script>
async function run(n){const r=await fetch('/api/scenario',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({name:n})});show(await r.json())}
async function replay(){const r=await fetch('/api/replay',{method:'POST'});show(await r.json())}
async function rst(){await fetch('/api/reset',{method:'POST'});show({reset:true})}
async function gq(){const r=await fetch('/graphql',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({query:'{ orders { id status erpRef attempts } }'})});document.getElementById('gqo').textContent=JSON.stringify(await r.json(),null,1)}
async function show(x){document.getElementById('last').textContent=JSON.stringify(x,null,1);refresh()}
async function refresh(){const s=await (await fetch('/api/state')).json();
document.getElementById('gates').innerHTML='<tr><th>Stage<th>Check<th>Status</tr>'+s.gates.stages.map(g=>`<tr><td>${g.stage}<td>${g.check}<td class=${g.passed?'ok':'no'}>${g.passed?'passed':'not yet'}</tr>`).join('');
const go=document.getElementById('go');go.className='go '+(s.gates.go_live?'g1':'g0');go.textContent=s.gates.go_live?'GO-LIVE: all gates passed':'NOT READY: '+s.gates.stages.filter(g=>!g.passed).length+' gate(s) still unproven. Dead letters waiting: '+s.dead_letters;
document.getElementById('log').textContent=s.log.map(l=>l.n+' ['+l.kind+'] '+l.msg).join('\\n')}
refresh()
</script>"""
