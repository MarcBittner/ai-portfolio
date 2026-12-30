(function () {
  "use strict";
  var h = React.createElement, api = IntakeWidget.api, useState = React.useState, useEffect = React.useEffect;
  var TABS = [["intake", "Patient widget"], ["portal", "Clinician portal"], ["release", "Release check"]];
  var TOUR = [
    ["intake", "1 of 3. This widget is what a customer embeds. Press “Fill with a made-up patient”, then “Send to the clinic”."],
    ["portal", "2 of 3. Urgent visits come first. Open one and send it to the partner record system. The first try times out; the retry delivers once."],
    ["release", "3 of 3. Tick “Rename chief_complaint” and check it. Other teams break, so it is blocked. Add the compatibility shim and it clears."]
  ];

  function Portal() {
    var list = useState([]), open = useState(null), error = useState("");
    function load() { api("/api/encounters").then(list[1]).catch(function (e) { error[1](e.message); }); }
    useEffect(load, []);
    function send(id) { api("/api/encounters/" + id + "/deliver", { method: "POST" }).then(load).catch(function (e) { error[1](e.message); }); }
    return h("section", null,
      h("h2", null, "Visit queue"),
      error[0] && h("p", { className: "banner bad", role: "alert" }, error[0]),
      list[0].map(function (e) {
        var last = e.attempts[e.attempts.length - 1], isOpen = open[0] === e.id;
        return h("article", { key: e.id, className: "card" },
          h("button", { className: "row", "aria-expanded": isOpen, onClick: function () { open[1](isOpen ? null : e.id); } },
            h("span", { className: "tag " + (e.urgency === "urgent" ? "bad" : "good") }, e.urgency), h("span", null, "#" + e.id + " " + e.chief_complaint)),
          isOpen && h("div", null,
            h("p", null, "Days: " + e.symptom_days + " · Allergies: " + e.allergies + " · Pharmacy: " + (e.pharmacy || "not given")),
            h("h3", null, "What the partner system receives"),
            h("pre", null, JSON.stringify(e.partner_record, null, 2)),
            h("button", { onClick: function () { send(e.id); }, disabled: last && last.outcome === "delivered" },
              !last ? "Send to partner" : last.outcome === "delivered" ? "Delivered" : "Retry"),
            h("ul", null, e.attempts.map(function (a) { return h("li", { key: a.attempt }, "Attempt " + a.attempt + ": " + a.outcome); }))));
      }));
  }

  function Release() {
    var meta = useState(null), picked = useState([]), shims = useState([]), result = useState(null), error = useState("");
    useEffect(function () { api("/api/contract").then(meta[1]).catch(function (e) { error[1](e.message); }); }, []);
    function run(changes, using) {
      api("/api/release-check", { method: "POST", body: { changes: changes, shims: using } }).then(result[1]).catch(function (e) { error[1](e.message); });
    }
    if (!meta[0]) return h("p", null, error[0] || "Loading…");
    var r = result[0];
    return h("section", null,
      h("h2", null, "Can this change ship? Contract " + meta[0].version),
      error[0] && h("p", { className: "banner bad", role: "alert" }, error[0]),
      Object.keys(meta[0].changes).map(function (id) {
        return h("label", { key: id, className: "check" }, h("input", { type: "checkbox", checked: picked[0].indexOf(id) >= 0, onChange: function (e) {
          picked[1](e.target.checked ? picked[0].concat(id) : picked[0].filter(function (x) { return x !== id; }));
          shims[1]([]); result[1](null);
        } }), meta[0].changes[id].label);
      }),
      h("button", { onClick: function () { run(picked[0], shims[0]); } }, "Check the change"),
      r && h("div", null,
        h("p", { className: "banner " + (r.release === "blocked" ? "bad" : "good"), role: "status" },
          r.release === "blocked" ? "Release blocked" : r.release === "clear" ? "Clear to release as " + r.version : "Nothing to ship",
          " · " + r.bump + " change · " + r.replayed + " stored visits replayed"),
        r.release === "blocked" && r.shims_available.length > 0 && h("button", { onClick: function () {
          var using = shims[0].concat(r.shims_available); shims[1](using); run(picked[0], using);
        } }, "Add compatibility shim"),
        r.consumers.map(function (c) {
          return h("article", { key: c.name, className: "card pad" },
            h("span", { className: "tag " + (c.breaks.length ? "bad" : "good") }, c.breaks.length ? "breaks" : "safe"), " ", h("strong", null, c.name), " · " + c.owner,
            c.breaks.length > 0 && h("ul", null, c.breaks.map(function (b) { return h("li", { key: b }, b); })));
        }),
        r.plan.length > 0 && h("div", null, h("h3", null, "Rollout plan"), h("ol", null, r.plan.map(function (p) { return h("li", { key: p }, p); })))));
  }

  function App() {
    var tab = useState("intake"), step = useState(-1);
    function go(n) { step[1](n); if (n >= 0) tab[1](TOUR[n][0]); }
    return h("main", null,
      h("h1", null, "Intake widget release desk"),
      h("p", { className: "note" }, "A demo with made-up clinic, patients and partner. Do not type real health information."),
      step[0] < 0 ? h("button", { className: "ghost", onClick: function () { go(0); } }, "Take the tour")
        : h("div", { className: "tour", role: "status" }, h("p", null, TOUR[step[0]][1]),
          step[0] > 0 && h("button", { onClick: function () { go(step[0] - 1); } }, "Back"),
          step[0] < TOUR.length - 1 && h("button", { onClick: function () { go(step[0] + 1); } }, "Next"),
          h("button", { className: "ghost", onClick: function () { go(-1); } }, "End tour")),
      h("nav", null, TABS.map(function (t) {
        return h("button", { key: t[0], "aria-current": tab[0] === t[0] ? "page" : undefined, onClick: function () { tab[1](t[0]); } }, t[1]);
      })),
      tab[0] === "intake" ? h("section", null, h("h2", null, "New visit"), h(IntakeWidget.Widget), h("p", null, h("a", { href: "/partner" }, "See the same widget embedded in another team's page")))
        : tab[0] === "portal" ? h(Portal) : h(Release));
  }
  ReactDOM.createRoot(document.getElementById("app")).render(h(App));
})();
