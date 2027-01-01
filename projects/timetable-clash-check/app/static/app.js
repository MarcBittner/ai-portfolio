(function () {
  const h = React.createElement;
  const { useState, useEffect } = React;

  async function call(path, body) {
    const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
    if (!r.ok) throw new Error("The server did not answer (" + r.status + "). Try again.");
    return r.json();
  }

  const many = (n, word) => n + " " + word + (n === 1 ? "" : word.endsWith("s") ? "es" : "s");

  function words(name) {
    const parts = name.split(" ");
    if (name.length <= 15 || parts.length < 2) return [name];
    let first = parts.shift();
    while (parts.length > 1 && (first + " " + parts[0]).length <= 15) first += " " + parts.shift();
    return [first, parts.join(" ")];
  }

  function Picture({ data, on, onLine, onClass, picked }) {
    const W = 132, columns = [1, 2, 3, 4, 5, 6, 7], place = {};
    columns.forEach((p) => {
      const ids = [];
      data.lines.filter((l) => l.period === p).forEach((l) => [l.a, l.b].forEach((i) => ids.includes(i) || ids.push(i)));
      ids.forEach((id, k) => (place[id] = { x: (p - 1) * W + 6, y: 36 + k * 62 }));
    });
    const height = Math.max(160, ...Object.values(place).map((n) => n.y + 60));
    const seen = {};
    return h("div", { className: "box" },
      h("svg", { viewBox: "0 0 " + W * 7 + " " + height, role: "img", "aria-label": "Seven periods, the classes that clash and how many students want both" },
        columns.map((p) => h("g", { key: p },
          h("rect", { x: (p - 1) * W, y: 0, width: W, height, fill: p % 2 ? "#f2f4f7" : "#fff" }),
          h("text", { x: (p - 1) * W + 8, y: 20, fontWeight: 700 }, "Period " + p))),
        data.lines.map((l) => {
          const a = place[l.a], b = place[l.b], k = (seen[l.period] = (seen[l.period] || 0) + 1);
          const x = a.x + 100, y1 = a.y + 20, y2 = b.y + 20, bend = x + 20 + (k % 3) * 11, my = (y1 + y2) / 2 + ((k % 3) - 1) * 9;
          const key = l.a + "|" + l.b;
          return h("g", { key, className: "edge" + (on === key ? " on" : ""), onClick: () => onLine(l) },
            h("path", { d: "M" + x + " " + y1 + " C" + bend + " " + y1 + " " + bend + " " + y2 + " " + x + " " + y2 }),
            h("circle", { cx: x + (bend - x) * 0.75, cy: my, r: 11 }),
            h("text", { x: x + (bend - x) * 0.75, y: my + 4, textAnchor: "middle" }, l.students));
        }),
        data.nodes.map((n) => {
          const at = place[n.id], w = words(n.name);
          return h("g", { key: n.id, className: "node" + (picked === n.id ? " on" : ""), onClick: () => onClass(n.id) },
            h("rect", { x: at.x, y: at.y, width: 100, height: 40, rx: 6 }),
            w.map((t, i) => h("text", { key: i, x: at.x + 50, y: at.y + (w.length === 1 ? 24 : 17 + i * 14), textAnchor: "middle" }, t)));
        })));
  }

  const STEPS = [
    ["find", "Press Find the clashes. The program seats all the students in the draft timetable and counts who is left short."],
    ["picture", "Each column is a period. A line joins two classes that are each taught once at the same time; the number is how many students want both. Press a line to read about them."],
    ["change", "Press a ready change. You see who gains and who loses a course before you take it."],
    ["release", "For whoever leads the people writing this program: run an update on five made-up schools before it ships."],
  ];

  function App() {
    const [start, setStart] = useState(null);
    const [data, setData] = useState(null);
    const [busy, setBusy] = useState("");
    const [error, setError] = useState("");
    const [line, setLine] = useState(null);
    const [cls, setCls] = useState("");
    const [period, setPeriod] = useState("1");
    const [teacher, setTeacher] = useState("");
    const [addPeriod, setAddPeriod] = useState("1");
    const [preview, setPreview] = useState(null);
    const [who, setWho] = useState("Counselor");
    const [notice, setNotice] = useState("");
    const [check, setCheck] = useState(null);
    const [fixed, setFixed] = useState(null);
    const [showLine, setShowLine] = useState(false);
    const [tour, setTour] = useState(-1);

    useEffect(() => { call("/api/start").then(setStart).catch((e) => setError(e.message)); }, []);
    useEffect(() => {
      document.body.classList.toggle("padded", tour >= 0);
      if (tour < 0) return;
      const el = document.getElementById(STEPS[tour][0]);
      document.querySelectorAll(".glow").forEach((x) => x.classList.remove("glow"));
      if (el) { el.classList.add("glow"); el.scrollIntoView({ block: "start", behavior: "smooth" }); }
      return () => el && el.classList.remove("glow");
    }, [tour, !!data]);

    useEffect(() => {
      const el = document.getElementById(preview ? "preview" : "behind");
      if (el) el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }, [preview, line]);

    async function run(label, work) {
      setBusy(label); setError("");
      try { await work(); } catch (e) { setError(e.message); }
      setBusy("");
    }
    const changes = data ? data.changes : [];
    const show = (d) => { setData(d); setLine(null); setPreview(null); };
    const find = () => run("find", async () => { show(await call("/api/state", { changes: [] })); setNotice(""); });
    const openLine = (l) => run("line", async () => setLine({ ...l, ...(await call("/api/line", { changes, a: l.a, b: l.b })) }));
    const pick = (id) => { setCls(id); setTeacher(""); setPreview(null); document.getElementById("pick").scrollIntoView({ block: "center", behavior: "smooth" }); };
    const look = (change) => run("preview", async () => { setNotice(""); setPreview(await call("/api/preview", { changes, change, who })); });
    const take = () => run("take", async () => {
      const d = await call("/api/take", { changes, change: preview.change, who });
      if (d.refused) return setPreview(d);
      show(d); setNotice("Taken. All students were seated again; the figures above are the new ones.");
    });
    const undo = (index) => run("undo", async () => {
      const d = await call("/api/undo", { changes, index });
      if (d.refused) return setNotice(d.refused);
      show(d); setNotice("Change " + (index + 1) + " was undone.");
    });
    const reset = () => { setCls(""); setTeacher(""); setNotice(""); setWho("Counselor"); setCheck(null); setFixed(null); setShowLine(false); find(); };

    const classes = data ? data.classes : [];
    const current = classes.find((c) => c.id === cls);
    const periods = [1, 2, 3, 4, 5, 6, 7].map((p) => h("option", { key: p, value: p }, "Period " + p));
    const c = data && data.clashes;

    return h("main", null,
      h("h1", null, "Which students cannot get the classes they asked for?"),
      h("p", null, "For the counselor or principal who builds next year’s school timetable. In: the 7 courses each of " + (start ? start.students : "the") + " students asked for, and a draft saying in which of the day’s 7 periods each class meets. A course such as Physics can have one class or several."),
      h("p", null, "Out: how many students miss at least one course, and which classes cause it by meeting at the same time. Then move a class, or add one more class of the same course, and see which students gain or lose a course."),
      h("p", { className: "muted" }, "A made-up school, already loaded: there is nothing to type or upload."),
      h("div", { className: "row", id: "find" },
        h("button", { className: "main", onClick: find, disabled: !!busy || !start }, busy === "find" ? "Seating the students…" : "Find the clashes")),
      h("button", { className: "link", onClick: () => setTour(0) }, "Walk me through this page (4 steps)"),
      error && h("p", { className: "bad", role: "alert" }, error),

      data && h("section", { id: "picture" },
        h("p", { className: "big" }, c.sentence),
        c.short > 0 && h("p", { className: "muted" }, (c.in_pairs + " of them want two once-only classes that meet at once. " + c.other_timing + " more cannot be helped by any seating order for another timing reason. " + c.full + " could fit the timetable but found a class full.").replace(/ 0 (more cannot|could fit)[^.]*\./g, "")),
        c.lines.length > 0 && h(React.Fragment, null,
          h("p", null, "The worst clashes. Press a line or its row to see the students. Press a class to change it."),
          h(Picture, { data: c, on: line && line.a + "|" + line.b, onLine: openLine, onClass: pick, picked: cls }),
          h("ul", { className: "pairs" }, c.lines.map((l) => h("li", { key: l.a + l.b },
            h("button", { className: line && line.a === l.a && line.b === l.b ? "on" : "", onClick: () => openLine(l) },
              "Period " + l.period + ": " + l.names + " · " + many(l.students, "student") + (l.students === 1 ? " wants both" : " want both")))))),
        line && h("div", { className: "card", id: "behind" },
          h("h2", null, line.names + ": " + many(line.count, "student")),
          h("ul", null, line.rows.map((r, i) => h("li", { key: i }, r))),
          line.more > 0 && h("p", null, "and " + line.more + " more."),
          h("button", { onClick: () => setLine(null) }, "Close"))),

      data && h("section", { id: "change" },
        h("h2", null, "Try a change"),
        h("p", null, "Nothing changes until you take it. Ready to try:"),
        h("div", { className: "row" }, start.presets.map((p) => h("button", { key: p.id, disabled: !!busy, onClick: () => look(p.change) }, p.label))),
        h("p", null, "Or pick your own:"),
        h("div", { className: "row", id: "pick" },
          h("select", { "aria-label": "Class", value: cls, onChange: (e) => pick(e.target.value) },
            h("option", { value: "" }, "Pick a class…"),
            classes.map((x) => h("option", { key: x.id, value: x.id }, x.id + " · period " + x.period + " · " + x.students + " of " + x.size + " seats")))),
        !current && h("p", { className: "muted" }, "Pick a class first; then you can move it or add another one."),
        current && h(React.Fragment, null,
          h("p", { className: "muted" }, current.id + " meets in period " + current.period + " with " + current.teacher_name + "."),
          h("div", { className: "row" },
            h("select", { "aria-label": "Move to period", value: period, onChange: (e) => setPeriod(e.target.value) }, periods),
            h("button", { disabled: !!busy, onClick: () => look({ type: "move", class: cls, period: +period }) }, "Move to this period: preview")),
          h("div", { className: "row" },
            h("select", { "aria-label": "Teacher for one more class", value: teacher, onChange: (e) => setTeacher(e.target.value) },
              h("option", { value: "" }, "Teacher…"),
              start.teachers.filter((t) => t.dept === start.departments[current.course]).map((t) => h("option", { key: t.id, value: t.id }, t.name + " (teaches " + classes.filter((x) => x.teacher === t.id).length + " of at most " + t.max + ")"))),
            h("select", { "aria-label": "Period of the new class", value: addPeriod, onChange: (e) => setAddPeriod(e.target.value) }, periods),
            h("button", { disabled: !!busy || teacher === "", title: teacher === "" ? "Pick a teacher first" : "", onClick: () => look({ type: "add", class: cls, period: +addPeriod, teacher: +teacher }) }, "Add one more class: preview"),
            teacher === "" && h("span", { className: "muted" }, "Pick a teacher to add a class."))),
        busy === "preview" && h("p", null, "Seating the students again…"),
        preview && (preview.refused
          ? h("div", { className: "card refused", id: "preview" }, h("p", { className: "bad" }, preview.refused), h("button", { onClick: () => setPreview(null) }, "Close"))
          : h("div", { className: "card", id: "preview" },
            h("h2", null, preview.what),
            h("p", { className: "big" }, "Students with every course: " + preview.before + " → " + preview.after),
            h("p", null, many(preview.gainers, "student") + " would get a course they are missing now."),
            preview.losers.length
              ? h(React.Fragment, null,
                h("p", { className: "bad" }, many(preview.losers.length, "student") + " would LOSE a course they have now:"),
                h("ul", null, preview.losers.slice(0, 10).map((l) => h("li", { key: l.id }, l.name + " loses " + l.loses.join(", ") + (l.gets.length ? ", gets " + l.gets.join(", ") : "")))),
                preview.losers.length > 10 && h("p", null, "and " + (preview.losers.length - 10) + " more."))
              : h("p", { className: "good" }, "No student loses a course."),
            preview.over_load.length
              ? preview.over_load.map((o) => h("p", { key: o.name, className: "bad" }, o.name + " would teach " + o.classes + " classes; the limit here is " + o.limit + "."))
              : h("p", null, "No teacher goes over the limit."),
            h("p", null, preview.over_size.length ? "Over size: " + preview.over_size.join(", ") : "No class goes over its size."),
            h("div", { className: "row" },
              h("label", null, "Who takes it: ", h("select", { value: who, onChange: (e) => setWho(e.target.value) }, h("option", null, "Counselor"), h("option", null, "Principal"))),
              h("button", { className: "main", disabled: !!busy, onClick: take }, busy === "take" ? "Taking…" : "Take this change"),
              h("button", { onClick: () => setPreview(null) }, "Leave it")))),
        h("h2", null, "Record of changes"),
        notice && h("p", { role: "status", className: notice.startsWith("Change ") && notice.includes("rests") ? "bad" : "good" }, notice),
        data.record.length === 0 && h("p", { className: "muted" }, "No change yet."),
        h("ul", null, data.record.map((r) => h("li", { key: r.number },
          r.number + ". " + r.who + (r.at ? ", " + new Date(r.at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "") + ": " + r.what + ". Students with every course " + r.before + " → " + r.after + " (" + r.gained + " gained a course, " + r.lost + " lost one). ",
          h("button", { disabled: !!busy, onClick: () => undo(r.number - 1) }, "Undo")))),
        h("button", { disabled: !!busy, onClick: reset }, "Reset to the first draft")),

      data && h("section", { id: "release" },
        h("h2", null, "Would an update to this program have harmed a school?"),
        h("p", null, "For whoever leads the engineers. Tonight’s update of the seating program gives more students every course they asked for. Before it ships, run it on five saved made-up schools and let a separate checker read the results."),
        h("button", { disabled: !!busy, onClick: () => run("check", async () => { setFixed(null); setCheck(await call("/api/update/tonight")); }) }, busy === "check" ? "Running five schools…" : "Check tonight’s update"),
        check && h("div", { className: "card refused" },
          h("p", { className: "big" }, check.sentence),
          h("ul", null, check.rules.map((r) => h("li", { key: r.text, className: r.broken ? "bad" : "" }, r.text + ": " + (r.broken ? "broken " + r.broken + " times" : "holds")))),
          h("ul", null, check.harmed.map((t, i) => h("li", { key: i }, t))),
          check.more > 0 && h("p", null, "and " + check.more + " more."),
          h("p", null, "Owner of the fault in this made-up setup: the Seating squad (the team that writes the seating program)."),
          h("div", { className: "row" },
            h("button", { onClick: () => setShowLine(!showLine) }, showLine ? "Hide the line" : "Show the line that is wrong"),
            h("button", { className: "main", disabled: !!busy, onClick: () => run("fix", async () => setFixed(await call("/api/update/repaired"))) }, busy === "fix" ? "Running five schools…" : "Run the repaired update")),
          showLine && h("pre", null, "# today: a period is free if the student has nothing in it\n" + check.today_line + "\n\n# tonight: also \"free\" if the class is taught only once\n" + check.update_line)),
        fixed && h("div", { className: "card" },
          h("p", { className: fixed.passed ? "big good" : "big bad" }, fixed.sentence),
          h("ul", null, fixed.schools.map((s) => h("li", { key: s.school }, "School " + s.school + ": " + s.today + " → " + s.update + " students with every course"))))),

      data && h("p", { className: "muted" }, "How it works: the program gives each student as many of their courses as fit, and moves another student only if that student keeps every course. A course with only one class a day is the hardest to fit, which is why ",
        h("a", { href: "https://ps.powerschool-docs.com/pssis-admin/latest/course-rank", target: "_blank", rel: "noreferrer" }, "scheduling software places them first"), ". Before a changed version of the program is used, comparing its answers with the old version’s is ",
        h("a", { href: "https://abseil.io/resources/swe-book/html/ch14.html", target: "_blank", rel: "noreferrer" }, "ordinary engineering practice"), "."),

      tour >= 0 && h("div", { className: "tour", role: "dialog", "aria-label": "Tour" },
        h("p", null, (tour + 1) + " of " + STEPS.length + ". " + STEPS[tour][1]),
        tour < STEPS.length - 1
          ? h(React.Fragment, null,
            h("button", { disabled: !!busy, onClick: async () => { if (tour === 0 && !data) await find(); setTour(tour + 1); } }, "Next"),
            h("button", { onClick: () => setTour(-1) }, "Close"))
          : h("button", { onClick: () => setTour(-1) }, "Done")));
  }

  ReactDOM.createRoot(document.getElementById("root")).render(h(App));
})();
