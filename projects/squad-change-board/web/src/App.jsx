import { useEffect, useState } from "react";

const LABEL = { backlog: "Backlog", doing: "Doing", review: "Review", shipped: "Shipped" };
const KIND = { feature: "New feature", redesign: "Redesign", removal: "Removal", bug: "Bug fix" };

async function call(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  return { ok: res.ok, data };
}

function Card({ item, columns, onMove, onTest }) {
  const next = columns[columns.indexOf(item.status) + 1];
  const [name, setName] = useState("");
  const needsTest = item.kind !== "removal" && item.status === "doing" && item.tests.length === 0;
  return (
    <div className={`card ${item.kind}`} data-testid={`item-${item.id}`}>
      <div className="meta"><span className="kind">{KIND[item.kind]}</span><span>{item.points} pts</span></div>
      <div className="title">{item.title}</div>
      <div className="small">on {item.target}{item.tests.length > 0 && ` · test: ${item.tests.join(", ")}`}</div>
      {item.blockers.length > 0 && <div className="warn">Needed by: {item.blockers.join(", ")}</div>}
      {needsTest && (
        <div className="row">
          <input value={name} placeholder="test name" onChange={(e) => setName(e.target.value)} />
          <button disabled={name.length < 3} onClick={() => { onTest(item.id, name); setName(""); }}>Name test</button>
        </div>
      )}
      {next && <button className="primary" onClick={() => onMove(item.id, next)}>Move to {LABEL[next]}</button>}
    </div>
  );
}

export default function App() {
  const [state, setState] = useState(null);
  const [msg, setMsg] = useState(null);
  const [form, setForm] = useState({ kind: "bug", title: "", target: "calendar", points: 2 });

  const apply = ({ ok, data }) => {
    if (ok) { setState(data); setMsg(null); } else setMsg(data.error || "Request failed");
  };
  useEffect(() => { call("/api/state").then(apply); }, []);
  if (!state) return <p className="loading">Loading board…</p>;

  const v = state.velocity;
  const max = Math.max(...v.history, 1);
  const move = (id, to) => call(`/api/items/${id}/move`, { to }).then(apply);

  return (
    <main>
      <header>
        <h1>Squad change board</h1>
        <p>One squad, one client product: ship features, redesigns, removals and bug fixes without breaking what depends on them. Try: move <b>Retire SMS reminders</b> to Doing, then name a test on the double-booking bug and ship it.</p>
      </header>
      {msg && <div className="error" role="alert">{msg}</div>}
      <section className="top">
        <div className="panel">
          <h2>Velocity</h2>
          <div className="bars">{v.history.map((p, i) => <div key={i} className="bar" style={{ height: `${(p / max) * 70 + 4}px` }} title={`${p} pts`}><span>{p}</span></div>)}</div>
          <p className="small"><b>{v.per_day}</b> pts/day over finished days · <b>{v.remaining}</b> pts left · {v.days_to_clear === null ? "no forecast" : <>about <b data-testid="forecast">{v.days_to_clear}</b> days to clear</>}</p>
          <button onClick={() => call("/api/next-day", {}).then(apply)}>End the day</button>
          <button className="ghost" onClick={() => call("/api/reset", {}).then(apply)}>Reset demo</button>
        </div>
        <div className="panel">
          <h2>Product features</h2>
          <ul className="features">
            {state.features.map((f) => (
              <li key={f.id} className={f.live ? "" : "gone"}>
                {f.name} <span className="small">v{f.version}{!f.live && " · not live"}{f.open_bugs > 0 && ` · ${f.open_bugs} open bug`}{f.needs.length > 0 && ` · needs ${f.needs.join(", ")}`}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="panel">
          <h2>Add a change</h2>
          <form onSubmit={(e) => { e.preventDefault(); call("/api/items", { ...form, points: Number(form.points) }).then((r) => { apply(r); if (r.ok) setForm({ ...form, title: "" }); }); }}>
            <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{Object.entries(KIND).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
            <input value={form.title} placeholder="What changes" onChange={(e) => setForm({ ...form, title: e.target.value })} />
            <select value={form.target} onChange={(e) => setForm({ ...form, target: e.target.value })}>{state.features.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}</select>
            <input type="number" min="1" max="13" value={form.points} onChange={(e) => setForm({ ...form, points: e.target.value })} />
            <button className="primary" disabled={form.title.length < 3}>Add to backlog</button>
          </form>
        </div>
      </section>
      <section className="board">
        {state.columns.map((col) => (
          <div className="col" key={col}>
            <h2>{LABEL[col]}</h2>
            {state.items.filter((i) => i.status === col).map((i) => <Card key={i.id} item={i} columns={state.columns} onMove={move} onTest={(id, name) => call(`/api/items/${id}/tests`, { name }).then(apply)} />)}
          </div>
        ))}
      </section>
    </main>
  );
}
