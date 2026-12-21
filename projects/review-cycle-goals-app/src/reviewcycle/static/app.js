const { createElement: h, useState, useEffect, useCallback } = React;

async function api(user, path, method = "GET", body) {
  const res = await fetch(path, {
    method,
    headers: { "X-User": user, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That request was not valid");
  return data;
}

function Notice({ note }) {
  return note ? h("div", { className: "msg " + note.kind, role: "status" }, note.text) : null;
}

function Progress({ value }) {
  return h("div", { className: "bar", title: value + "%" }, h("i", { style: { width: value + "%" } }));
}

function Goals({ user, owner, data, editable, reload, say }) {
  const [title, setTitle] = useState("");
  const [weight, setWeight] = useState(20);
  const run = (fn) => fn().then(reload).catch((e) => say({ kind: "err", text: e.message }));
  return h("div", { className: "card" },
    h("h2", null, "Goals ", h("span", { className: "muted" }, "weighted progress " + data.weighted_progress + "%")),
    h(Progress, { value: data.weighted_progress }),
    data.goals.map((g) => h("div", { className: "goal", key: g._id },
      h("div", { className: "row" }, h("strong", null, g.title), h("span", { className: "pill" }, "weight " + g.weight)),
      h("div", { className: "row" },
        h(Progress, { value: g.progress }), h("span", null, g.progress + "%"),
        editable && h("input", { type: "range", min: 0, max: 100, step: 10, value: g.progress, "aria-label": "progress for " + g.title,
          onChange: (e) => run(() => api(user, "/api/goals/" + g._id, "PATCH", { progress: +e.target.value }).then(() => say(null))) })))),
    editable && h("div", { className: "row", style: { marginTop: 10 } },
      h("input", { placeholder: "New goal", value: title, onChange: (e) => setTitle(e.target.value), "aria-label": "new goal title" }),
      h("input", { type: "number", min: 1, max: 100, value: weight, style: { width: 80 }, onChange: (e) => setWeight(+e.target.value), "aria-label": "new goal weight" }),
      h("button", { onClick: () => run(() => api(user, "/api/goals", "POST", { title, weight }).then(() => { setTitle(""); say({ kind: "ok", text: "Goal added" }); })) }, "Add goal")));
}

function ReviewBox({ user, owner, review, kind, canWrite, reload, say, label }) {
  const [rating, setRating] = useState(4);
  const [text, setText] = useState("");
  const done = review && review[kind];
  const submit = () => api(user, `/api/employees/${owner}/reviews/${kind}`, "POST", { rating, text })
    .then(() => { say({ kind: "ok", text: label + " submitted" }); reload(); })
    .catch((e) => say({ kind: "err", text: e.message }));
  return h("div", { className: "card" },
    h("h2", null, label, " ", h("span", { className: "pill" }, done ? "submitted" : "not submitted")),
    done ? h("p", null, h("strong", null, "Rating " + done.rating + "/5. "), done.text)
      : canWrite ? h("div", { className: "row", style: { display: "grid" } },
          h("label", null, "Rating ", h("select", { value: rating, onChange: (e) => setRating(+e.target.value) }, [1, 2, 3, 4, 5].map((n) => h("option", { key: n, value: n }, n)))),
          h("textarea", { value: text, placeholder: "Write your review", onChange: (e) => setText(e.target.value), "aria-label": label + " text" }),
          h("div", null, h("button", { onClick: submit }, "Submit " + label.toLowerCase())))
        : h("p", { className: "muted" }, "Nothing to write here for this user right now."));
}

function Summary({ user, tick }) {
  const [rows, setRows] = useState([]);
  useEffect(() => { api(user, "/api/summary").then((d) => setRows(d.teams)); }, [user, tick]);
  return h("div", { className: "card" }, h("h2", null, "Cycle summary by team"),
    h("table", null, h("thead", null, h("tr", null, ["Team", "People", "Avg goal progress", "Self-reviews", "Manager reviews"].map((c) => h("th", { key: c }, c)))),
      h("tbody", null, rows.map((r) => h("tr", { key: r.team },
        h("td", null, r.team), h("td", null, r.people), h("td", null, r.avg_progress + "%"),
        h("td", null, r.self_done + "/" + r.people), h("td", null, r.mgr_done + "/" + r.people))))));
}

function Audit({ user, tick }) {
  const [rows, setRows] = useState([]);
  useEffect(() => { api(user, "/api/audit").then((d) => setRows(d.entries)); }, [user, tick]);
  return h("div", { className: "card" }, h("h2", null, "Activity log"),
    h("table", null, h("tbody", null, rows.slice(0, 8).map((r, i) => h("tr", { key: i },
      h("td", { className: "muted" }, r.at.slice(11, 19)), h("td", null, r.actor), h("td", null, r.action), h("td", null, r.detail))))));
}

function App() {
  const [user, setUser] = useState("ana");
  const [me, setMe] = useState(null);
  const [target, setTarget] = useState("ana");
  const [data, setData] = useState(null);
  const [note, say] = useState(null);
  const [tick, setTick] = useState(0);

  const loadMe = useCallback(() => api(user, "/api/me").then((m) => { setMe(m); return m; }), [user]);
  useEffect(() => { say(null); loadMe().then((m) => setTarget(m.user.role === "employee" ? m.user._id : m.user.role === "hr" ? "ana" : m.reports[0]._id)); }, [user]);
  const reload = useCallback(() => {
    setTick((t) => t + 1);
    loadMe();
    return api(user, "/api/employees/" + target).then(setData).catch((e) => { setData(null); say({ kind: "err", text: e.message }); });
  }, [user, target, loadMe]);
  useEffect(() => { if (me) reload(); }, [target, me && me.user._id]);

  if (!me) return h("p", { style: { padding: 20 } }, "Loading…");
  const open = me.cycle.status === "open";
  const isSelf = target === user;
  const isMgrOf = me.reports.some((r) => r._id === target);
  const toggle = () => api(user, "/api/cycle/status", "POST", { status: open ? "closed" : "open" }).then(() => { say({ kind: "ok", text: "Cycle is now " + (open ? "closed" : "open") }); reload(); }).catch((e) => say({ kind: "err", text: e.message }));

  return h("div", null,
    h("header", null,
      h("h1", null, "Review cycle and goals"),
      h("span", null, me.cycle.name, " ", h("span", { className: "pill " + me.cycle.status }, me.cycle.status)),
      h("label", { style: { marginLeft: "auto" } }, "Viewing as ",
        h("select", { value: user, onChange: (e) => setUser(e.target.value), "aria-label": "viewing as" },
          me.people.map((p) => h("option", { key: p._id, value: p._id }, p.name + " (" + p.role + ")"))))),
    h("main", null,
      h("div", { className: "card try" }, h("h2", null, "Try this (3 minutes)"), h("ol", null,
        h("li", null, "As Ana: drag a goal's progress, then add a goal with weight 50. The weights stop at 100."),
        h("li", null, "Switch to Devon (manager) and open Cy: the manager review is refused because Cy has not written a self-review. Open Ben instead and write his."),
        h("li", null, "Switch to Cy: submit a two-word self-review (refused), then a real sentence (accepted). Devon can now review Cy."),
        h("li", null, "Switch to Hana (HR): read the team summary, close the cycle, then switch back to Ana. Every edit is refused while closed."))),
      user === "hana" && h("div", { className: "row" }, h("button", { onClick: toggle }, open ? "Close the cycle" : "Reopen the cycle")),
      me.user.role === "manager" && h("div", { className: "row" }, "Your reports: ",
        me.reports.map((r) => h("button", { key: r._id, className: r._id === target ? "" : "ghost", onClick: () => setTarget(r._id) }, r.name))),
      me.user.role === "hr" && h("div", { className: "row" }, "Open an employee: ",
        me.people.filter((p) => p.role === "employee").map((p) => h("button", { key: p._id, className: p._id === target ? "" : "ghost", onClick: () => setTarget(p._id) }, p.name))),
      h(Notice, { note }),
      data && h("div", { style: { display: "grid", gap: 16 } },
        h("h2", { style: { margin: 0 } }, data.name),
        h(Goals, { user, owner: target, data, editable: isSelf && open, reload, say }),
        h(ReviewBox, { user, owner: target, review: data.review, kind: "self", canWrite: isSelf && open, reload, say, label: "Self-review" }),
        h(ReviewBox, { user, owner: target, review: data.review, kind: "manager", canWrite: isMgrOf && open, reload, say, label: "Manager review" })),
      user === "hana" && h(Summary, { user, tick }),
      h(Audit, { user, tick }),
      h("p", { className: "muted" }, "Data store: " + me.store + ". Sample people only. ",
        h("a", { href: "#", onClick: (e) => { e.preventDefault(); api(user, "/api/reset", "POST").then(() => { say({ kind: "ok", text: "Sample data restored" }); reload(); }); } }, "Restore sample data"))));
}

ReactDOM.createRoot(document.getElementById("root")).render(h(App));
