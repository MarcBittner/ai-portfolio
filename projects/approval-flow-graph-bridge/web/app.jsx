import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";

const api = async (path, body) => {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  return { status: r.status, body: await r.json() };
};
const label = (r) => (r.status === "done" ? r.outcome : r.status);

function Approvals({ meta, state, setState, selected, setSelected }) {
  const [flow, setFlow] = useState("expense");
  const [vals, setVals] = useState({ title: "Conference travel", amount: 1800 });
  const [actor, setActor] = useState("mia");
  const [note, setNote] = useState("");
  const form = meta.flows.find((f) => f.id === flow).form;

  const pick = (id) => {
    setFlow(id);
    const f = meta.flows.find((x) => x.id === id).form;
    setVals(Object.fromEntries(f.map((x) => [x.name, x.sample])));
  };
  const submit = async (e) => {
    e.preventDefault();
    const r = await api("/api/requests", { flow, requester: "alex", ...vals });
    setNote(r.status === 201 ? `Started ${r.body.id}` : `Rejected: ${r.body.error}`);
    if (r.status === 201) setSelected(r.body.id);
  };
  const decide = async (id, decision) => {
    const r = await api(`/api/runs/${id}/decision`, { decision, by: actor });
    setNote(r.status === 200 ? `${meta.people[actor].name} chose ${decision}` : `Refused (${r.status}): ${r.body.error}`);
  };
  const advance = async (hours) => {
    const r = await api("/api/clock/advance", { hours });
    setState(r.body);
    setNote(`Clock moved ${hours} h`);
  };
  const reset = async () => { setState((await api("/api/reset", {})).body); setSelected(null); setNote("Reset"); };

  return (<>
    <section className="card">
      <h2>1. Submit a request as Alex</h2>
      <form onSubmit={submit}>
        <label>Flow
          <select id="flow" value={flow} onChange={(e) => pick(e.target.value)}>{meta.flows.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}</select>
        </label>
        {form.map((f) => (
          <label key={f.name}>{f.label}
            <input name={f.name} type={f.type} value={vals[f.name] ?? ""} onChange={(e) => setVals({ ...vals, [f.name]: e.target.value })} />
          </label>))}
        <div className="row"><button className="b" id="submit">Start the flow</button><span id="note" className="mut">{note}</span></div>
      </form>
      <p className="mut" style={{ marginTop: 10 }}>Under 500 dollars (or 7 days) routes by itself; above that the flow posts to a Teams channel and waits for a person.</p>
    </section>
    <section className="card">
      <h2>3. Teams channel and SharePoint list (simulated Graph)</h2>
      {state.messages.length === 0 && <p className="mut">No messages yet.</p>}
      {state.messages.slice(-6).map((m) => <div className="msg" key={m.id}><b>#{m.channelId}</b> {m.body.content}</div>)}
      <h2 style={{ marginTop: 12 }}>List items</h2>
      {state.items.length === 0 && <p className="mut">No list items yet.</p>}
      {state.items.map((i) => <div className="msg" key={i.id}>{i.fields.Title} · ${i.fields.Amount} · <span className={`tag ${i.fields.Status}`}>{i.fields.Status}</span></div>)}
    </section>
    <section className="card full">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h2>2. Decide, and let time pass</h2>
        <div className="row">
          <label style={{ margin: 0 }}>Act as
            <select id="actor" value={actor} onChange={(e) => setActor(e.target.value)}>{Object.entries(meta.people).map(([k, p]) => <option key={k} value={k}>{p.name}</option>)}</select>
          </label>
          <button className="b alt" id="plus24" onClick={() => advance(24)}>+24 h</button>
          <button className="b alt" id="plus48" onClick={() => advance(48)}>+48 h</button>
          <button className="b alt" onClick={reset}>Reset</button>
          <span className="mut">Clock: hour {state.clock}</span>
        </div>
      </div>
      {state.runs.length === 0 && <p className="mut">Nothing yet. Submit a request first.</p>}
      {[...state.runs].reverse().map((r) => (
        <div className="run" key={r.id} data-run={r.id}>
          <div className="row">
            <b>{r.id}</b> {r.input.title} · ${r.input.amount} <span className={`tag ${label(r)}`}>{label(r)}</span>
            {r.status === "waiting" && <>
              <span className="mut">waiting for {r.pending.escalated ? `${r.pending.role} or ${r.pending.escalateTo}` : r.pending.role}</span>
              <button className="b" data-act="approve" onClick={() => decide(r.id, "approve")}>Approve</button>
              <button className="b bad" data-act="reject" onClick={() => decide(r.id, "reject")}>Reject</button>
            </>}
            <button className="b alt" onClick={() => setSelected(r.id)}>Show flow path</button>
          </div>
          <ol className="trail">{r.trail.map((t, i) => <li key={i}>hour {t.at}: {t.detail}</li>)}</ol>
        </div>))}
    </section>
  </>);
}

function FlowView({ meta, state, selected }) {
  const run = state.runs.find((r) => r.id === selected) || state.runs.at(-1);
  const [flowId, setFlowId] = useState("expense");
  const [flow, setFlow] = useState(null);
  const id = run ? run.flow : flowId;
  useEffect(() => { api(`/api/flow?id=${id}`).then((r) => setFlow(r.body)); }, [id]);
  const hit = new Set(run ? run.trail.map((t) => t.node) : []);
  return (
    <section className="card full">
      <h2>The flow definition the runtime executes {run ? `(path of ${run.id} highlighted)` : ""}</h2>
      {!run && <select value={flowId} onChange={(e) => setFlowId(e.target.value)}>{meta.flows.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}</select>}
      {flow && <div id="flowmap">{flow.nodes.map((n) => <span key={n.id} className={`node ${hit.has(n.id) ? "hit" : ""}`}><b>{n.type}</b> {n.id}{n.wires ? <span className="mut"> → {n.wires.map((w) => w.join("+") || "·").join(" | ")}</span> : null}</span>)}</div>}
      <p className="mut" style={{ marginTop: 10 }}>Each node is a small JavaScript handler in the runtime, wired the way a Node-RED flow is wired: outputs list the next node ids. The switch node has one output per rule; the approval node has two (approved, declined).</p>
    </section>);
}

function Security() {
  const [out, setOut] = useState(null);
  const probe = async (kind) => setOut((await api("/api/probe", { kind })).body);
  const kinds = [["no-token", "No token"], ["tampered", "Tampered token"], ["expired", "Expired token"], ["wrong-scope", "Token without the Teams scope"]];
  return (
    <section className="card full">
      <h2>Enterprise sign-in checks on the Graph-style API</h2>
      <p className="mut">The flow runtime gets a short-lived bearer token for exactly the scopes a step needs. Each button sends a bad call; the API must refuse it.</p>
      <div className="row">{kinds.map(([k, l]) => <button key={k} className="b alt" data-probe={k} onClick={() => probe(k)}>{l}</button>)}</div>
      {out && <pre id="probe">{`${out.kind}: HTTP ${out.status}\n${JSON.stringify(out.body, null, 2)}${out.claims ? `\ntoken scopes: ${out.claims.scp}` : ""}`}</pre>}
      <p className="mut">The Graph API here is a stand-in served by this app, not a Microsoft tenant: same URL shape, status codes and scope rules, no real Microsoft data.</p>
    </section>);
}

function App() {
  const [meta, setMeta] = useState(null);
  const [state, setState] = useState({ clock: 0, runs: [], messages: [], items: [] });
  const [tab, setTab] = useState("approvals");
  const [selected, setSelected] = useState(null);
  const refresh = () => api("/api/state").then((r) => setState(r.body));
  useEffect(() => {
    api("/api/meta").then((r) => setMeta(r.body));
    refresh();
    const es = new EventSource("/api/events");
    ["run", "message", "item", "reset"].forEach((e) => es.addEventListener(e, refresh));
    return () => es.close();
  }, []);
  if (!meta) return <p style={{ padding: 24 }}>Loading…</p>;
  return (<>
    <header>
      <h1>Approval flows that talk to Microsoft 365</h1>
      <p className="mut">A Node.js flow runtime runs forms, approvals and reminders, and calls a Teams and SharePoint style Graph API with scoped tokens. This console is React; follow the three numbered cards.</p>
    </header>
    <nav>{[["approvals", "Approvals"], ["flow", "Flow definition"], ["security", "Sign-in checks"]].map(([k, l]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}</nav>
    <main>
      {tab === "approvals" && <Approvals {...{ meta, state, setState, selected, setSelected }} />}
      {tab === "flow" && <FlowView {...{ meta, state, selected }} />}
      {tab === "security" && <Security />}
    </main>
  </>);
}

createRoot(document.getElementById("root")).render(<App />);
