const h = React.createElement;
const { useState, useEffect, useRef } = React;
const money = (n) => "$" + n.toLocaleString("en-US");
const TOUR = [
  ["#portfolio", "Every practice that is joining, with its go-live date and whether it can make it. Tap one to work on it."],
  ["#feeds", "Data quality checks on what the practice's systems sent. Each is real SQL run on the server. Press a fix and watch the count and the dollars change."],
  ["#controls", "Security and compliance gates. Marking one done moves the earliest possible date."],
  ["#warehouse", "Only clean charges load into the warehouse. Download them as CSV."],
  ["#report", "The status note for a product chief, written from the same numbers. Copy it."],
];

function Tour({ step, setStep }) {
  useEffect(() => {
    if (step === null) return;
    const el = document.querySelector(TOUR[step][0]);
    el.classList.add("lit");
    el.scrollIntoView({ block: "start", behavior: "smooth" });
    return () => el.classList.remove("lit");
  }, [step]);
  if (step === null) return null;
  return h("div", { id: "tour", role: "dialog", "aria-label": "Guided tour" },
    h("p", null, h("b", null, `${step + 1} of ${TOUR.length}. `), TOUR[step][1]),
    h("button", { onClick: () => setStep(step + 1 < TOUR.length ? step + 1 : null) }, step + 1 < TOUR.length ? "Next" : "Finish"),
    h("button", { className: "quiet", onClick: () => setStep(null) }, "Close tour"));
}

function Check({ c, onFix }) {
  const cls = c.count === 0 ? "ok" : c.blocking ? "bad" : "warn";
  return h("li", null,
    h("div", { className: "row" },
      h("span", { className: "pill " + cls }, c.count === 0 ? "clean" : `${c.count} rows`),
      h("div", { className: "grow" }, h("b", null, c.title), h("small", null, c.feed + (c.blocking ? "" : " · does not block"))),
      h("button", { onClick: () => onFix(c.id), className: c.fixed ? "quiet" : "", disabled: !c.fixed && c.count === 0 }, c.fixed ? "Undo" : c.fix)),
    h("details", null, h("summary", null, "SQL and sample rows"), h("pre", null, c.sql),
      c.sample.length ? h("div", { className: "scroll" }, h("table", null,
        h("thead", null, h("tr", null, c.columns.map((x) => h("th", { key: x }, x)))),
        h("tbody", null, c.sample.map((r, i) => h("tr", { key: i }, r.map((v, j) => h("td", { key: j }, v === "" ? "(empty)" : v))))))) : h("p", null, "No rows.")));
}

function App() {
  const [choices, setChoices] = useState({});
  const [data, setData] = useState(null);
  const [sel, setSel] = useState("juniper");
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [step, setStep] = useState(null);
  const seq = useRef(0);
  useEffect(() => {
    const n = ++seq.current;
    fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ practices: choices }) })
      .then((r) => { if (!r.ok) throw new Error("The server answered " + r.status); return r.json(); })
      .then((d) => { if (n === seq.current) { setData(d); setError(""); setCopied(false); } })
      .catch((e) => n === seq.current && setError(e.message + ". Reload the page to try again."));
  }, [choices]);
  if (!data) return h("p", null, error || "Loading…");
  const p = data.practices.find((x) => x.id === sel);
  const mine = choices[sel] || {};
  const change = (patch) => setChoices({ ...choices, [sel]: { ...mine, ...patch } });
  const toggle = (field, id) => {
    const set = new Set(mine[field] || []);
    set.has(id) ? set.delete(id) : set.add(id);
    change({ [field]: [...set] });
  };
  const top = Math.max(1, ...p.warehouse.by_service.map((x) => x[1]));
  const query = (mine.fixes || []).map((f) => "fixes=" + f).join("&");
  return h("div", null,
    h("div", { className: "actions" },
      h("button", { onClick: () => setStep(0) }, "Take the tour"),
      h("button", { className: "quiet", onClick: () => { setChoices({}); setStep(null); } }, "Start over")),
    error && h("p", { className: "bad pill", role: "alert" }, error),
    h("section", { id: "portfolio" }, h("h2", null, "Practices joining"),
      h("div", { className: "cards" }, data.practices.map((x) =>
        h("button", { key: x.id, className: "card" + (x.id === sel ? " on" : ""), "aria-pressed": x.id === sel, onClick: () => setSel(x.id) },
          h("b", null, x.name), h("span", { className: "pill " + { Ready: "ok", "On track": "warn", "At risk": "bad" }[x.status] }, x.status),
          h("small", null, `${x.doctors} cardiologists, ${x.sites} site${x.sites > 1 ? "s" : ""} · go-live ${x.golive}`), h("small", null, `${x.blockers.length} open`))))),
    h("section", null, h("h2", null, p.name), h("p", null, p.stack),
      h("label", null, "Target go-live ", h("input", { type: "date", value: p.golive, min: data.today, onChange: (e) => e.target.value && change({ golive: e.target.value }) })),
      h("p", { id: "verdict" }, h("b", null, p.status + ". "), p.blockers.length ? `${p.blockers.length} things open; the open controls allow ${p.earliest} at the earliest.` : "Nothing open blocks go-live.")),
    h("section", { id: "feeds" }, h("h2", null, "Feed quality"), h("ul", null, p.checks.map((c) => h(Check, { key: c.id, c, onFix: (id) => toggle("fixes", id) })))),
    h("section", { id: "controls" }, h("h2", null, "Security and compliance gates"),
      h("ul", null, p.controls.map((c) => h("li", { key: c.id, className: "row" },
        h("span", { className: "pill " + (c.done ? "ok" : "bad") }, c.done ? "done" : "open"),
        h("div", { className: "grow" }, h("b", null, c.title), h("small", null, `${c.owner} · ${c.days} days${c.note ? " · " + c.note : ""}`)),
        (!c.done || (mine.done || []).includes(c.id)) && h("button", { onClick: () => toggle("done", c.id), className: c.done ? "quiet" : "" }, c.done ? "Reopen" : "Mark done"))))),
    h("section", { id: "warehouse" }, h("h2", null, "Warehouse load"),
      h("p", null, `${p.warehouse.rows} charges load: ${money(p.warehouse.loaded)}. Held back or sent twice: ${money(p.warehouse.held)}.`),
      h("ul", null, p.warehouse.by_service.map(([k, v]) => h("li", { key: k, className: "bar" }, h("span", null, k), h("i", { style: { width: (100 * v) / top + "%" } }), h("em", null, money(v))))),
      h("a", { className: "btn", href: `/api/warehouse/${p.id}.csv?${query}` }, "Download CSV")),
    h("section", { id: "report" }, h("h2", null, "Status note"), h("pre", { className: "wrap" }, p.report),
      h("button", { onClick: () => navigator.clipboard.writeText(p.report).then(() => setCopied(true), () => setError("Copy failed; select the text instead")) }, copied ? "Copied" : "Copy the note")),
    h(Tour, { step, setStep }));
}

ReactDOM.createRoot(document.getElementById("root")).render(h(App));
