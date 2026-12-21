(function () {
  const h = React.createElement;
  const { useState, useEffect, useCallback } = React;
  const STATUSES = ["open", "in_progress", "done"];

  async function call(url, opts) {
    const r = await fetch(url, opts);
    const body = await r.json();
    return { ok: r.ok, body, queries: r.headers.get("X-DB-Queries") };
  }
  const post = (url, data, method) => call(url, { method: method || "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) });
  const Pill = ({ v }) => h("span", { className: "pill " + v }, v.replace("_", " "));

  function TaskTable({ tasks, onStatus }) {
    return h("table", null,
      h("thead", null, h("tr", null, ["#", "Task", "Property", "Assignee", "Priority", "Status"].map((c) => h("th", { key: c }, c)))),
      h("tbody", null, tasks.map((t) => h("tr", { key: t.id },
        h("td", null, t.id), h("td", null, t.title), h("td", null, t.property && t.property.name), h("td", null, t.assignee ? t.assignee.name : "unassigned"),
        h("td", null, h(Pill, { v: t.priority })),
        h("td", null, onStatus ? h("select", { value: t.status, "aria-label": "status of task " + t.id, onChange: (e) => onStatus(t.id, e.target.value) }, STATUSES.map((s) => h("option", { key: s, value: s }, s.replace("_", " ")))) : h(Pill, { v: t.status }))))));
  }

  function Board() {
    const [status, setStatus] = useState("");
    const [tasks, setTasks] = useState([]);
    const [info, setInfo] = useState({});
    const [summary, setSummary] = useState(null);
    const load = useCallback(async () => {
      const url = "/api/tasks?limit=12" + (status ? "&status=" + status : "");
      const r = await call(url);
      setTasks(r.body); setInfo({ url, queries: r.queries });
      setSummary((await call("/api/summary")).body);
    }, [status]);
    useEffect(() => { load(); }, [load]);
    const change = async (id, s) => { await post("/api/tasks/" + id, { status: s }, "PATCH"); load(); };
    return h("div", { className: "card" },
      h("p", { className: "step" }, "Step 1. Filter the board, then change a task's status. Each action is a plain REST call; the line under the filter shows the request and how many SQL statements it cost."),
      h("div", { className: "row" }, h("label", null, "Status "), h("select", { id: "filter", value: status, onChange: (e) => setStatus(e.target.value) }, [""].concat(STATUSES).map((s) => h("option", { key: s, value: s }, s ? s.replace("_", " ") : "all")))),
      summary && h("div", { className: "meta", id: "summary" }, "Totals: ", STATUSES.map((s) => h("span", { key: s }, s.replace("_", " "), " ", h("b", null, summary.by_status[s] || 0), "  "))),
      h("div", { className: "meta", id: "reqinfo" }, "GET ", h("code", null, info.url), " ran ", h("b", null, info.queries), " SQL statement(s), property and assignee joined in the same query."),
      h(TaskTable, { tasks, onStatus: change }));
  }

  const SAMPLES = {
    "Narrow: ids and titles": "{\n  tasks(status: \"open\", limit: 5) {\n    id\n    title\n  }\n}",
    "Nested: with property and assignee": "{\n  tasks(status: \"open\", limit: 5) {\n    id\n    title\n    priority\n    property { name city }\n    assignee { name kind }\n  }\n}",
    "Property tree": "{\n  properties {\n    name\n    tasks { title status assignee { name } }\n  }\n}",
  };
  function Graph() {
    const [name, setName] = useState("Nested: with property and assignee");
    const [query, setQuery] = useState(SAMPLES[name]);
    const [res, setRes] = useState(null);
    const run = async () => setRes(await post("/graphql", { query }));
    return h("div", { className: "card" },
      h("p", { className: "step" }, "Step 2. Same data, other interface. Pick a query, run it, then compare the SQL statement count. The resolver joins property and assignee only when the query selects them, so asking for more does not add a statement per row."),
      h("div", { className: "row" }, h("select", { id: "sample", value: name, onChange: (e) => { setName(e.target.value); setQuery(SAMPLES[e.target.value]); setRes(null); } }, Object.keys(SAMPLES).map((k) => h("option", { key: k }, k))), h("button", { className: "act", id: "run", onClick: run }, "Run query")),
      h("textarea", { id: "query", rows: 9, value: query, onChange: (e) => setQuery(e.target.value), "aria-label": "GraphQL query" }),
      res && h("div", { className: "meta", id: "gqlinfo" }, "POST /graphql answered with ", h("b", null, res.queries), " SQL statement(s)."),
      res && h("pre", { id: "gqlout" }, JSON.stringify(res.body, null, 2).slice(0, 2500)));
  }

  const EXAMPLES = ["Guests say the hot tub is not heating and they arrive tomorrow", "The bathroom smells and there is hair in the shower", "We are almost out of coffee and toilet paper", "Could we get a crib and two extra towels?"];
  function Triage() {
    const [text, setText] = useState(EXAMPLES[0]);
    const [out, setOut] = useState(null);
    const [propId, setPropId] = useState(1);
    const [created, setCreated] = useState(null);
    const [busy, setBusy] = useState(false);
    const go = async () => { setBusy(true); setCreated(null); setOut((await post("/api/triage", { text })).body); setBusy(false); };
    const create = async () => {
      const r = await post("/api/tasks", { title: out.title, type: out.type, priority: out.priority, notes: text, property_id: Number(propId) });
      setCreated(r.body);
    };
    return h("div", { className: "card" },
      h("p", { className: "step" }, "Step 3. Turn a free-text message into a typed task. A language model suggests the type, priority and title; the reply is checked against the same allowed values the database uses, and keyword rules take over if the model is down or answers badly. The label says which one answered."),
      h("div", { className: "row" }, EXAMPLES.map((e, i) => h("button", { key: i, className: "act alt", onClick: () => setText(e) }, "Example " + (i + 1)))),
      h("textarea", { id: "msg", rows: 3, value: text, onChange: (e) => setText(e.target.value), "aria-label": "message" }),
      h("div", { className: "row" }, h("button", { className: "act", id: "suggest", disabled: busy, onClick: go }, busy ? "Working..." : "Suggest a task")),
      out && h("div", { id: "suggestion" },
        h("div", { className: "meta" }, "Type ", h("b", null, out.type), " · priority ", h(Pill, { v: out.priority }), " · title ", h("b", null, out.title)),
        h("div", { className: "meta" }, "Answered by: ", h("span", { className: out.source.startsWith("model") ? "tag" : "tag warn", id: "source" }, out.source)),
        h("div", { className: "row" }, h("label", null, "Property "), h("select", { id: "prop", value: propId, onChange: (e) => setPropId(e.target.value) }, [1, 2, 3, 4, 5, 6].map((n) => h("option", { key: n, value: n }, "Property " + n))), h("button", { className: "act", id: "create", onClick: create }, "Create the task"))),
      created && h("div", { className: "meta", id: "created" }, "Created task #", h("b", null, created.id), " at ", created.property.name, ". It is now on the board in tab 1."));
  }

  function App() {
    const [tab, setTab] = useState(0);
    const tabs = ["1 Task board (REST)", "2 Same data (GraphQL)", "3 Triage a message"];
    return h("div", null, h("nav", null, tabs.map((t, i) => h("button", { key: t, className: i === tab ? "on" : "", onClick: () => setTab(i) }, t))), [h(Board), h(Graph), h(Triage)][tab]);
  }
  ReactDOM.createRoot(document.getElementById("root")).render(h(App));
})();
