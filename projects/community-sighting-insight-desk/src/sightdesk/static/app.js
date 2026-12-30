(function () {
  const h = React.createElement;
  const { useState, useEffect, useRef } = React;
  const STORE = "sightdesk-v1";
  const SAMPLE = { reporter: "Transit agency", text: "Our proxy blocked a sync.cdn-files[.]example request from a ticket kiosk." };
  const STEPS = [
    ["feed", "Members of a made-up community report what they saw. Code pulls out addresses, domains, file hashes and vulnerability ids."],
    ["insights", "Sightings that share an indicator form one insight. Every sentence cites its sightings: tap an id to see the source. Confidence counts independent reporters."],
    ["insights", "Nothing is published until you approve it. Approve an insight and watch the block list fill."],
    ["report", "Add a sighting (the sample works). An approved insight that changes goes back to review and leaves the block list."],
    ["insights", "Open “Check a summary” and draft one with a model, or write your own. Sentences the sightings do not support are refused."],
  ];

  async function api(path, body) {
    const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    if (!r.ok) {
      let msg = "The server answered " + r.status;
      try { const d = (await r.json()).detail; msg = Array.isArray(d) ? d.map((e) => e.loc.slice(1).join(" ") + ": " + e.msg).join("; ") : d; } catch (e) { /* keep status */ }
      throw new Error(msg);
    }
    return r.json();
  }

  function load() {
    try { const s = JSON.parse(localStorage.getItem(STORE)); if (s && Array.isArray(s.added) && s.decisions) return s; } catch (e) { /* start fresh */ }
    return { added: [], decisions: {} };
  }

  function Cited({ text, pick }) {
    return h(React.Fragment, null, text.split(/(\[S-\d+\])/).map((part, i) => {
      const m = part.match(/^\[(S-\d+)\]$/);
      return m ? h("button", { key: i, className: "cite", onClick: () => pick(m[1]), "aria-label": "Show sighting " + m[1] }, m[1]) : part;
    }));
  }

  function Checker({ cluster, added, pick }) {
    const [text, setText] = useState("");
    const [res, setRes] = useState(null);
    const [busy, setBusy] = useState(false);
    const run = async (path, body) => {
      setBusy(true); setRes(null);
      try { const r = await api(path, body); if (r.text) setText(r.text); setRes(r); } catch (e) { setRes({ error: e.message }); }
      setBusy(false);
    };
    const passed = res && res.sentences && res.sentences.every((s) => s.ok);
    return h("details", null,
      h("summary", null, "Check a summary"),
      h("button", { disabled: busy, onClick: () => run("/api/draft", { added, key: cluster.key }) }, busy ? "Working…" : "Draft with a model"),
      h("button", { className: "quiet", onClick: () => { setRes(null); setText("All 40 members were hit by 8.8.8.8 [" + cluster.sightings[0] + "]. An attacker is inside the network."); } }, "Try a bad one"),
      h("label", { htmlFor: "t" + cluster.key }, "Summary text"),
      h("textarea", { id: "t" + cluster.key, value: text, maxLength: 2000, onChange: (e) => { setText(e.target.value); setRes(null); } }),
      h("button", { disabled: busy || !text.trim(), onClick: () => run("/api/check", { added, key: cluster.key, text }) }, "Check sentences"),
      res && h("div", { role: "status" },
        res.error && h("p", { className: "bad" }, res.error),
        res.model && h("p", { className: "note" }, "Written by " + res.model + ", then checked by code."),
        res.note && h("p", { className: "note" }, "No model draft (" + res.note + "). The rule-built summary is shown and checked."),
        res.sentences && h("ul", null, res.sentences.map((s, i) => h("li", { key: i, className: s.ok ? "good" : "bad" }, (s.ok ? "Supported: " : "Refused, " + s.why + ": "), h(Cited, { text: s.text, pick })))),
        res.sentences && h("p", null, passed ? "Every sentence is supported." : "At least one sentence is not supported.")));
  }

  function Insight({ c, added, decide, pick }) {
    return h("article", { "data-key": c.key },
      h("h3", null, c.title),
      h("p", null, h("span", { className: "tag " + c.confidence }, c.confidence + " confidence"),
        h("span", { className: "tag " + c.status }, { waiting: "waiting for review", changed: "changed since your decision: review again", approved: "approved", rejected: "rejected" }[c.status])),
      h("ul", null, c.summary.map((s, i) => h("li", { key: i }, h(Cited, { text: s, pick })))),
      h("button", { disabled: c.status === "approved", onClick: () => decide(c, "approved") }, "Approve"),
      h("button", { className: "no", disabled: c.status === "rejected", onClick: () => decide(c, "rejected") }, "Reject"),
      h(Checker, { key: c.fingerprint, cluster: c, added, pick }));
  }

  function App() {
    const [state, setState] = useState(load);
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [form, setForm] = useState({ reporter: "", text: "" });
    const [formError, setFormError] = useState("");
    const [hit, setHit] = useState("");
    const [step, setStep] = useState(-1);
    const [tries, setTries] = useState(0);
    const seq = useRef(0);

    useEffect(() => {
      localStorage.setItem(STORE, JSON.stringify(state));
      const n = ++seq.current;
      api("/api/board", state).then((d) => { if (n === seq.current) { setData(d); setError(""); } }, (e) => { if (n === seq.current) setError(e.message); });
    }, [state, tries]);

    useEffect(() => {
      if (step >= 0) document.getElementById(STEPS[step][0]).scrollIntoView({ behavior: "smooth", block: "start" });
    }, [step]);

    const pick = (id) => { setHit(id); const el = document.getElementById(id); if (el) el.scrollIntoView({ behavior: "smooth", block: "center" }); };
    const decide = (c, verdict) => setState((s) => ({ ...s, decisions: { ...s.decisions, [c.key]: { verdict, fingerprint: c.fingerprint } } }));
    const submit = (e) => {
      e.preventDefault();
      if (!form.reporter.trim() || !form.text.trim()) return setFormError((form.reporter.trim() ? "What was seen" : "Reporter") + ": must not be empty.");
      if (state.added.length >= 20) return setFormError("This demo holds 20 added sightings. Press Start over.");
      setFormError("");
      setState((s) => ({ ...s, added: [...s.added, form] }));
      setForm({ reporter: "", text: "" });
    };
    const spot = (id) => (step >= 0 && STEPS[step][0] === id ? "spot" : "");

    return h(React.Fragment, null,
      h("header", null,
        h("h1", null, "Sighting insight desk"),
        h("p", null, "Community cyber sightings become cited insights that a person approves."),
        h("p", { className: "note" }, "All reporters, sightings and indicators are synthetic (made up). An independent portfolio demo. What you add stays in your browser; the server keeps none of it, and a model draft sends the insight's sightings to a model service."),
        h("button", { onClick: () => setStep(0) }, "Guided tour"),
        h("button", { className: "quiet", onClick: () => { setState({ added: [], decisions: {} }); setHit(""); setStep(-1); setFormError(""); } }, "Start over")),
      h("main", null,
        error && h("section", { role: "alert" }, h("p", { className: "bad" }, "Could not load the board: " + error), h("button", { onClick: () => setTries(tries + 1) }, "Try again")),
        !data ? !error && h("p", null, "Loading…") : h("div", { className: "cols" },
          h("div", { id: "insights", className: spot("insights") },
            h("h2", null, "Insights"),
            data.clusters.map((c) => h(Insight, { key: c.key, c, added: state.added, decide, pick }))),
          h("div", null,
            h("section", null, h("h2", null, "Published block list"),
              data.block_list.length ? h("ul", { id: "blocklist" }, data.block_list.map((v) => h("li", { key: v }, h("code", null, v.length === 64 ? v : v.replaceAll(".", "[.]")))))
                : h("p", { className: "note" }, "Empty. Only indicators from approved insights, seen by two or more reporters, appear here.")),
            h("section", { id: "report", className: spot("report") }, h("h2", null, "Add a sighting"),
              h("form", { onSubmit: submit, noValidate: true },
                h("label", { htmlFor: "reporter" }, "Reporter"),
                h("input", { id: "reporter", value: form.reporter, maxLength: 60, onChange: (e) => setForm({ ...form, reporter: e.target.value }) }),
                h("label", { htmlFor: "seen" }, "What was seen (made-up details only)"),
                h("textarea", { id: "seen", value: form.text, maxLength: 600, onChange: (e) => setForm({ ...form, text: e.target.value }) }),
                h("button", { type: "submit" }, "Add sighting"),
                h("button", { type: "button", className: "quiet", onClick: () => { setForm(SAMPLE); setFormError(""); } }, "Fill sample"),
                formError && h("p", { className: "bad", role: "alert" }, formError))),
            h("section", { id: "feed", className: spot("feed") }, h("h2", null, "Sightings (" + data.observations.length + ")"),
              h("ul", null, data.observations.slice().reverse().map((o) => h("li", { key: o.id, id: o.id, className: hit === o.id ? "hit" : "" },
                h("strong", null, o.id + " · " + o.reporter), h("div", null, o.text),
                h("div", { className: "note" }, o.indicators.length ? o.indicators.length + " indicator(s) found" : "No indicator found: kept, not grouped"))))))),
        h("p", { className: "note" }, "React front end, Python (FastAPI) back end. Grouping, counts, confidence and the sentence check are code; a model only words a draft.")),
      step >= 0 && h("div", { className: "tour", role: "dialog", "aria-label": "Guided tour" },
        h("p", null, "Step " + (step + 1) + " of " + STEPS.length + ". " + STEPS[step][1]),
        step > 0 && h("button", { onClick: () => setStep(step - 1) }, "Back"),
        h("button", { onClick: () => setStep(step + 1 < STEPS.length ? step + 1 : -1) }, step + 1 < STEPS.length ? "Next" : "Finish"),
        h("button", { onClick: () => setStep(-1) }, "Close")));
  }

  ReactDOM.createRoot(document.getElementById("root")).render(h(App));
})();
