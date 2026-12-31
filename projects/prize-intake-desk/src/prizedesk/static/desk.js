const h = React.createElement;
const { useState, useEffect } = React;
const visitor = sessionStorage.v || (sessionStorage.v = Math.random().toString(36).slice(2) + Date.now());

async function api(path, method = "GET", body) {
  const r = await fetch(path, { method, headers: { "x-visitor-id": visitor, "content-type": "application/json" }, body: body && JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : data.detail.map((d) => d.loc.at(-1) + ": " + d.msg).join("; "));
  return data;
}

const TOUR = [
  ["competitor", "S-101", "1 of 4. A competitor's view. Each rule is checked and the sentence behind it is quoted. Change “Days tested” to 10, press “Check my submission” and watch rule R4 fail."],
  ["competitor", "S-101", "2 of 4. The rules assistant, lower on this page. Ask about the energy limit: it answers with the rule. Ask about travel costs: it says it cannot, and hands the question to staff."],
  ["judge", "S-101", "3 of 4. A judge's view. A suggested score comes with its evidence. Move one score 2 points away and save: a note is required. Team Saltwell is recused; team Fogcatch waits for staff."],
  ["mentors", "S-102", "4 of 4. Mentor matching. Ranked by shared topics and open places. A mentor tied to the team is shown and blocked, with the reason."],
];

const WORD = { pass: "Pass", fail: "Fails", check: "Needs a person" };

function Findings({ items }) {
  return items.map((f) => h("div", { className: "find " + f.state, key: f.rule },
    h("span", { className: "tag" }, WORD[f.state]), h("strong", null, f.rule + " " + f.title), h("div", null, f.note),
    f.quote && h("q", null, f.quote)));
}

function Competitor({ sub, reload }) {
  const [form, setForm] = useState(sub);
  const [msg, setMsg] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  useEffect(() => { setForm(sub); setMsg(""); }, [sub.id, sub.summary, sub.days, sub.litres, sub.kwh]);
  const field = (key, label, type = "number") => h("label", null, label,
    h("input", { type, step: "any", value: form[key], onChange: (e) => setForm({ ...form, [key]: e.target.value }) }));
  async function save(e) {
    e.preventDefault();
    const { lead, members, litres, kwh, days, summary } = form;
    try {
      await api("/api/submissions/" + sub.id, "PUT", { lead, members: Number(members), litres: Number(litres), kwh: Number(kwh), days: Number(days), summary });
      await reload();
      setMsg("Checked.");
    } catch (err) { setMsg(err.message); }
  }
  async function ask(e) {
    e.preventDefault();
    try { setAnswer(await api("/api/ask", "POST", { question })); } catch (err) { setAnswer({ text: err.message }); }
  }
  return h("div", null,
    h("div", { className: "two" },
      h("form", { className: "card", onSubmit: save },
        h("h2", null, "Your submission"),
        h("div", { className: "grid" }, field("lead", "Team lead", "text"), field("members", "People"), field("litres", "Litres a day"), field("kwh", "kWh a litre"), field("days", "Days tested")),
        h("label", null, "Summary", h("textarea", { rows: 9, value: form.summary, onChange: (e) => setForm({ ...form, summary: e.target.value }) })),
        h("div", { className: "row" }, h("button", { className: "main" }, "Check my submission"), h("span", { role: "status" }, msg))),
      h("div", { className: "card" }, h("h2", null, "Pre-screen"), h(Findings, { items: sub.findings }))),
    h("form", { className: "card", onSubmit: ask },
      h("h2", null, "Ask about the rules"),
      h("label", null, "Your question", h("input", { value: question, placeholder: "What is the energy limit?", onChange: (e) => setQuestion(e.target.value) })),
      h("div", { className: "row" }, h("button", { className: "main" }, "Ask"),
        ["What is the energy limit?", "Who pays for travel?"].map((q) => h("button", { type: "button", key: q, onClick: () => setQuestion(q) }, q))),
      answer && h("div", { className: "find " + (answer.answered ? "pass" : "check"), role: "status" },
        answer.rule && h("strong", null, answer.rule + " " + answer.title), h("div", null, answer.text))));
}

function Judge({ sub, judge, reload }) {
  const start = () => Object.fromEntries(sub.suggested.map((s) => [s.key, sub.final ? sub.final[s.key] : s.score]));
  const [scores, setScores] = useState(start);
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => { setScores(start()); setNote(sub.final ? sub.final.note : ""); setMsg(""); }, [sub.id, sub.summary]);
  const flags = sub.findings.filter((f) => f.state !== "pass");
  async function save(e) {
    e.preventDefault();
    try {
      await api("/api/submissions/" + sub.id + "/score", "POST", { ...scores, note });
      await reload();
      setMsg("Score saved.");
    } catch (err) { setMsg(err.message); }
  }
  return h("div", { className: "two" },
    h("div", { className: "card" }, h("h2", null, "Before you score"),
      flags.length ? h(Findings, { items: flags }) : h("p", null, "No flags from the pre-screen."),
      h("h3", null, "Summary"), h("p", null, sub.summary)),
    sub.recused
      ? h("div", { className: "card" }, h("h2", null, "Recused"), h("p", null, judge + " " + sub.recused + " and cannot score it."))
      : h("form", { className: "card", onSubmit: save }, h("h2", null, "Score (" + judge + ")"),
        sub.suggested.map((s) => h("div", { key: s.key, className: "find" },
          h("label", null, s.label + " (suggested " + s.score + ")", " ",
            h("select", { value: scores[s.key], onChange: (e) => setScores({ ...scores, [s.key]: Number(e.target.value) }) },
              [1, 2, 3, 4, 5].map((n) => h("option", { key: n, value: n }, n)))),
          s.evidence.length ? s.evidence.map((q) => h("q", { key: q }, q)) : h("q", null, "No sentence found for this."))),
        h("label", null, "Note", h("textarea", { rows: 3, value: note, onChange: (e) => setNote(e.target.value) })),
        h("div", { className: "row" }, h("button", { className: "main" }, "Save score"),
          h("span", { role: "status", className: msg === "Score saved." ? "" : "err" }, msg)),
        sub.final && h("p", null, "Recorded total: " + sub.final.total + " of 15.")));
}

function Mentors({ sub }) {
  return h("div", { className: "card" }, h("h2", null, "Mentors for " + sub.team), h("p", { className: "muted" }, "Team topics: " + sub.topics.join(", ")),
    sub.mentors.map((m) => h("div", { key: m.name, className: "find " + (m.blocked ? "fail" : "pass") },
      h("strong", null, m.name), h("div", null, m.blocked || "Shares " + m.shared.join(", ") + ". Open places: " + m.open + "."))));
}

function Staff({ subs, rules }) {
  const state = (s) => s.findings.some((f) => f.state === "fail") ? "Held: fails a rule" : s.final ? "Scored " + s.final.total + " of 15" : s.findings.some((f) => f.state === "check") ? "A person must check a claim" : "Ready for judges";
  return h("div", { className: "two" },
    h("div", { className: "card" }, h("h2", null, "Intake"), subs.map((s) => h("div", { key: s.id, className: "find" }, h("strong", null, s.id + " " + s.team), h("div", null, state(s))))),
    h("div", { className: "card" }, h("h2", null, "Competition rules"), rules.map((r) => h("p", { key: r.id }, h("strong", null, r.id + " " + r.title + ". "), r.text))));
}

const VIEWS = [["competitor", "Competitor"], ["judge", "Judge"], ["mentors", "Mentors"], ["staff", "Staff"]];

function App() {
  const [desk, setDesk] = useState(null);
  const [tab, setTab] = useState("competitor");
  const [sid, setSid] = useState("S-101");
  const [step, setStep] = useState(null);
  const [error, setError] = useState("");
  const reload = () => api("/api/desk").then(setDesk).catch((e) => setError(e.message));
  useEffect(() => { reload(); }, []);
  if (!desk) return h("main", null, error || "Loading…");
  const sub = desk.submissions.find((s) => s.id === sid);
  const go = (n) => { setStep(n); if (n !== null) { setTab(TOUR[n][0]); setSid(TOUR[n][1]); window.scrollTo(0, 0); } };
  return h("main", null,
    h("h1", null, "Prize intake desk"),
    h("p", { className: "muted" }, "A demo for a made-up competition, the " + desk.prize + ". Every team and person is invented. No AI model is called: written rules do the screening, answering, suggesting and matching, so each result can be checked."),
    h("div", { className: "card tour" }, step === null
      ? h("div", { className: "row" }, h("span", null, "One submission seen by a competitor, a judge, a mentor matcher and staff."), h("button", { onClick: () => go(0) }, "Start the tour"))
      : h("div", null, h("p", { role: "status" }, TOUR[step][2]), h("div", { className: "row" },
        step > 0 && h("button", { onClick: () => go(step - 1) }, "Back"),
        step < TOUR.length - 1 && h("button", { onClick: () => go(step + 1) }, "Next"),
        h("button", { onClick: () => go(null) }, "End tour")))),
    h("nav", null, VIEWS.map(([k, label]) => h("button", { key: k, className: tab === k ? "on" : "", "aria-pressed": tab === k, onClick: () => setTab(k) }, label)),
      h("select", { "aria-label": "Team", value: sid, onChange: (e) => setSid(e.target.value) }, desk.submissions.map((s) => h("option", { key: s.id, value: s.id }, "Team " + s.team))),
      h("button", { onClick: () => api("/api/reset", "POST").then(() => location.reload()) }, "Reset")),
    tab === "competitor" && h(Competitor, { key: sid, sub, reload }),
    tab === "judge" && h(Judge, { key: sid, sub, judge: desk.judge, reload }),
    tab === "mentors" && h(Mentors, { sub }),
    tab === "staff" && h(Staff, { subs: desk.submissions, rules: desk.rules }));
}

ReactDOM.createRoot(document.getElementById("root")).render(h(App));
