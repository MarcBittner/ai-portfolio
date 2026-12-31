const h = React.createElement;
const { useEffect, useState, useRef } = React;

const CLEAR = [{ x: 2.5, y: 4, alt: 150 }, { x: 3.2, y: 5.2, alt: 180 }, { x: 2, y: 5.6, alt: 160 }];
const FLAWED = [{ x: 3, y: 7, alt: 120 }, { x: 7, y: 6.4, alt: 150 }, { x: 5.3, y: 3, alt: 150 }];

async function call(path, method = "GET", body) {
  const res = await fetch(path, { method, headers: body ? { "content-type": "application/json" } : {}, body: body && JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    const error = new Error(Array.isArray(d) ? d.map((e) => `${e.loc.slice(1).join(".")}: ${e.msg}`).join("; ") : d || "The desk did not answer");
    error.status = res.status;
    throw error;
  }
  return data;
}

function MissionMap({ range, desk, onAdd }) {
  const size = range.size;
  const y = (v) => size - v;
  const points = [range.home, ...desk.waypoints.map((w) => [w.x, w.y]), range.home];
  const tap = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    const round = (v) => Math.round(Math.min(size, Math.max(0, v)) * 100) / 100;
    onAdd(round(((e.clientX - box.left) / box.width) * size), round(size - ((e.clientY - box.top) / box.height) * size));
  };
  return h("svg", { viewBox: `0 0 ${size} ${size}`, className: "map", onClick: tap, role: "img", "aria-label": "Map of the invented test range. Tap to add a point." },
    Array.from({ length: 9 }, (_, i) => h("path", { key: i, className: "grid", d: `M${i + 1} 0V${size}M0 ${i + 1}H${size}` })),
    h("circle", { className: "link", cx: range.home[0], cy: y(range.home[1]), r: range.link_km }),
    range.hills.map((hill, i) => h("g", { key: i },
      h("circle", { className: "hill", cx: hill.x, cy: y(hill.y), r: hill.r }),
      h("circle", { className: "hill", cx: hill.x, cy: y(hill.y), r: hill.r / 2 }),
      h("text", { x: hill.x, y: y(hill.y) + 0.1 }, `hill ${hill.h} m`))),
    h("polygon", { className: "nofly", points: range.restricted.map((p) => `${p[0]},${y(p[1])}`).join(" ") }),
    h("text", { x: 5.3, y: y(4.7) }, "restricted"),
    desk.waypoints.length > 0 && h("polyline", { className: "route", points: points.map((p) => `${p[0]},${y(p[1])}`).join(" ") }),
    h("rect", { className: "home", x: range.home[0] - 0.18, y: y(range.home[1]) - 0.18, width: 0.36, height: 0.36 }),
    h("text", { x: range.home[0], y: y(range.home[1]) + 0.55 }, "launch"),
    desk.waypoints.map((w, i) => h("g", { key: i },
      h("circle", { className: "wp", cx: w.x, cy: y(w.y), r: 0.25 }),
      h("text", { className: "num", x: w.x, y: y(w.y) + 0.11 }, i + 1))));
}

const TOUR = [
  ["Load a plan with mistakes", "A route over a hill and through the restricted area. The checks name each leg that fails.", "Load the flawed plan"],
  ["Repair it", "Load a route that passes every check. You can also remove points and tap the map yourself.", "Load the clear plan"],
  ["Send it for review", "The operator submits. A submitted plan cannot be released yet.", "Submit for review"],
  ["Approve as flight lead", "A second role approves this exact version of the plan.", "Approve as flight lead"],
  ["Release to the aircraft", "Back as operator. The release is simulated.", "Release"],
  ["Try to change it", "Changing a released plan voids the approval. Watch the log.", "Raise point 1 by 10 m"],
];

function App() {
  const [range, setRange] = useState(null);
  const [desk, setDesk] = useState(null);
  const [role, setRole] = useState("operator");
  const [alt, setAlt] = useState(150);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(0);
  const lock = useRef(false);

  const open = async () => {
    try {
      setRange(await call("api/range"));
      setDesk(await call("api/desks", "POST"));
      setStep(0);
      setError("");
    } catch (e) {
      setError(e.message);
    }
  };
  useEffect(() => { open(); }, []);

  if (!desk || !range) return h("main", null, error ? h("p", { className: "error" }, error, " ", h("button", { onClick: open }, "Try again")) : "Loading the desk…");

  const run = async (fn) => {
    if (lock.current) return false;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      setDesk(await fn());
      return true;
    } catch (e) {
      if (e.status === 404) await open();
      setError(e.message);
      return false;
    } finally {
      lock.current = false;
      setBusy(false);
    }
  };
  const save = (waypoints, aircraft = desk.aircraft) => run(() => call(`api/desks/${desk.id}/plan`, "PUT", { aircraft, waypoints }));
  const act = (action, as = role) => {
    setRole(as);
    return run(() => call(`api/desks/${desk.id}/act`, "POST", { action, role: as, reason }));
  };
  const tourDo = async () => {
    const steps = [
      () => save(FLAWED, "KT-1"),
      () => save(CLEAR, "KT-1"),
      () => act("submit", "operator"),
      () => act("approve", "lead"),
      () => act("release", "operator"),
      () => save(desk.waypoints.map((w, i) => (i ? w : { ...w, alt: Math.min(500, w.alt + 10) }))),
    ];
    if (await steps[step]()) setStep(step + 1);
  };

  const { result } = desk;
  const craft = range.aircraft[desk.aircraft];
  const failed = result.checks.filter((c) => !c.ok).length;
  return h("main", null,
    h("header", null,
      h("h1", null, "Mission release desk"),
      h("p", null, "A drone flight plan is released only after it passes its checks and a second role approves that exact version. The range, aircraft and people are invented; nothing flies.")),
    h("section", { className: "tour", "aria-live": "polite" },
      step < TOUR.length
        ? [h("strong", { key: "t" }, `Tour ${step + 1} of ${TOUR.length}: ${TOUR[step][0]}`),
           h("p", { key: "p" }, TOUR[step][1]),
           h("button", { key: "b", className: "primary", disabled: busy, onClick: tourDo }, TOUR[step][2])]
        : [h("strong", { key: "t" }, "Tour finished"), h("p", { key: "p" }, "Tap the map to plan your own route.")],
      h("button", { className: "plain", disabled: busy, onClick: () => { setRole("operator"); setReason(""); open(); } }, "Start over")),
    error && h("p", { className: "error", role: "alert" }, error),
    h("div", { className: "cols" },
      h("section", null,
        h("div", { className: "row" },
          h("label", null, "Aircraft ", h("select", { value: desk.aircraft, onChange: (e) => save(desk.waypoints, e.target.value) },
            Object.entries(range.aircraft).map(([id, a]) => h("option", { key: id, value: id }, `${id} (battery ${a.battery}%, firmware ${a.firmware})`)))),
          h("label", null, "Height of next point, m ", h("input", { type: "number", min: 20, max: 500, step: 10, value: alt, onChange: (e) => setAlt(e.target.value) }))),
        h(MissionMap, { range, desk, onAdd: (x, y) => {
          if (desk.waypoints.length >= 20) return setError("A plan holds at most 20 points");
          save([...desk.waypoints, { x, y, alt: Math.round(Math.min(500, Math.max(20, Number(alt) || 150))) }]);
        } }),
        desk.waypoints.length === 0
          ? h("p", { className: "muted" }, "No points yet. Tap the map to add one.")
          : h("ol", { className: "points" }, desk.waypoints.map((w, i) => h("li", { key: i },
              h("span", null, `${w.x.toFixed(1)} east, ${w.y.toFixed(1)} north, ${w.alt} m`),
              h("button", { "aria-label": `Remove point ${i + 1}`, disabled: busy, onClick: () => save(desk.waypoints.filter((_, j) => j !== i)) }, "Remove"))))),
      h("section", null,
        h("h2", null, result.ok ? "All checks pass" : `${failed} ${failed === 1 ? "check fails" : "checks fail"}`),
        h("p", { className: "muted" }, `${result.distance_km} km, about ${result.minutes} min on ${desk.aircraft} at ${craft.speed_ms} m/s`),
        h("ul", { className: "checks" }, result.checks.map((c) => h("li", { key: c.key, className: c.ok ? "ok" : "bad" },
          h("b", null, c.ok ? "Pass" : "Fail"), h("div", null, c.title, h("small", null, c.detail))))),
        h("h2", null, "Release"),
        h("p", null, "Status: ", h("span", { className: `status ${desk.status}` }, desk.status), ` · plan version ${desk.version}`),
        h("div", { className: "row" },
          h("label", null, "Acting as ", h("select", { value: role, onChange: (e) => setRole(e.target.value) },
            h("option", { value: "operator" }, "Operator"), h("option", { value: "lead" }, "Flight lead")))),
        h("div", { className: "row" },
          ["submit", "approve", "release", "return"].map((a) => h("button", { key: a, disabled: busy, onClick: () => act(a) }, a[0].toUpperCase() + a.slice(1)))),
        h("label", { className: "block" }, "Reason when returning a plan", h("input", { value: reason, maxLength: 200, onChange: (e) => setReason(e.target.value) })),
        h("h2", null, "Log"),
        desk.log.length ? h("ul", { className: "log" }, desk.log.map((l, i) => h("li", { key: desk.log.length - i }, l))) : h("p", { className: "muted" }, "Nothing has happened yet."))));
}

ReactDOM.createRoot(document.getElementById("root")).render(h(App));
