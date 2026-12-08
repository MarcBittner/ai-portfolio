/* Drop-in analytics widget: Analytics.mount(element, {token, apiBase, mode, suggestions}) */
(function () {
  const CSS = `
.ea{font:14px/1.45 system-ui,sans-serif;color:#1c2330;max-width:860px}
.ea *{box-sizing:border-box}
.ea-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0}
.ea input[type=text]{flex:1;min-width:240px;padding:9px 11px;border:1px solid #b9c2d0;border-radius:6px;font:inherit}
.ea button,.ea select{padding:8px 12px;border:1px solid #b9c2d0;border-radius:6px;background:#fff;font:inherit;cursor:pointer}
.ea button.primary{background:#1f5eff;color:#fff;border-color:#1f5eff}
.ea button:disabled{opacity:.5;cursor:wait}
.ea-chip{font-size:12px;padding:3px 9px!important;border-radius:99px!important;background:#eef2fb!important}
.ea-card{border:1px solid #d5dbe6;border-radius:8px;padding:14px;margin:10px 0;background:#fff}
.ea-card h3{margin:0 0 4px;font-size:15px}
.ea-badge{display:inline-block;font-size:12px;padding:2px 8px;border-radius:99px;background:#eef2fb;margin-right:6px}
.ea-badge.warn{background:#fff3d6}.ea-badge.bad{background:#fde1e1}.ea-badge.ok{background:#dcf5e4}
.ea-big{font-size:34px;font-weight:600;margin:8px 0}
.ea table{border-collapse:collapse;width:100%;font-size:13px;margin-top:8px}
.ea td,.ea th{border-bottom:1px solid #e6eaf1;padding:4px 8px;text-align:left}
.ea td.n,.ea th.n{text-align:right;font-variant-numeric:tabular-nums}
.ea pre{background:#10151f;color:#cfe3ff;padding:10px;border-radius:6px;overflow:auto;font-size:12px;white-space:pre-wrap}
.ea-muted{color:#5b6678;font-size:12px}
.ea-pins{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:10px}
.ea svg text{font:11px system-ui,sans-serif;fill:#394150}
`;
  const NS = "http://www.w3.org/2000/svg";
  function h(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") e.className = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v);
    }
    for (const c of kids.flat()) if (c != null) e.append(c);
    return e;
  }
  function s(tag, attrs, text) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    if (text != null) e.textContent = text;
    return e;
  }
  const fmt = (m, v) => typeof v !== "number" ? String(v)
    : m.startsWith("Transfers") ? v.toLocaleString()
    : m.includes("%") ? v + "%" : "$" + v.toLocaleString(undefined, {maximumFractionDigits: 2});

  function chart(res) {
    const rows = res.rows, m = res.metric_label;
    if (res.chart === "number") return h("div", {class: "ea-big"}, fmt(m, rows[0].value));
    const W = 760, pad = 50, max = Math.max(...rows.map(r => r.value), 1);
    if (res.chart === "line") {
      const H = 220, n = rows.length, x = i => pad + (n < 2 ? 0 : i * (W - pad - 20) / (n - 1)),
        y = v => H - 30 - (v / max) * (H - 60);
      const svg = s("svg", {viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img",
        "aria-label": res.title});
      svg.append(s("line", {x1: pad, y1: H - 30, x2: W - 10, y2: H - 30, stroke: "#b9c2d0"}));
      svg.append(s("text", {x: 4, y: 20}, fmt(m, max)));
      svg.append(s("polyline", {fill: "none", stroke: "#1f5eff", "stroke-width": 2,
        points: rows.map((r, i) => `${x(i)},${y(r.value)}`).join(" ")}));
      const step = Math.max(1, Math.ceil(n / 8));
      rows.forEach((r, i) => {
        svg.append(s("circle", {cx: x(i), cy: y(r.value), r: 3, fill: "#1f5eff"}));
        if (i % step === 0) svg.append(s("text", {x: x(i), y: H - 12, "text-anchor": i === 0 ? "start" : i === n - 1 ? "end" : "middle"}, String(r.group)));
      });
      return svg;
    }
    const bh = 26, H = rows.length * bh + 10, lw = 150;
    const svg = s("svg", {viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img", "aria-label": res.title});
    rows.forEach((r, i) => {
      const w = (r.value / max) * (W - lw - 110);
      svg.append(s("text", {x: 0, y: i * bh + 18}, String(r.group)));
      svg.append(s("rect", {x: lw, y: i * bh + 4, width: Math.max(w, 1), height: 18, fill: "#1f5eff", rx: 3}));
      svg.append(s("text", {x: lw + w + 6, y: i * bh + 18}, fmt(m, r.value)));
    });
    return svg;
  }

  function table(res) {
    const grouped = !!res.spec.group_by;
    return h("table", {},
      h("tr", {}, grouped ? h("th", {}, res.spec.group_by) : null, h("th", {class: "n"}, res.metric_label)),
      res.rows.map(r => h("tr", {}, grouped ? h("td", {}, String(r.group)) : null,
        h("td", {class: "n"}, fmt(res.metric_label, r.value)))));
  }

  function plannerBadges(res) {
    const p = res.planner || {}, out = [];
    if (res.mode === "rules") out.push(h("span", {class: "ea-badge"}, "plan: rules (no model)"));
    else if (p.used === "model") {
      const t = p.tier === "fallback" || p.tier === "offline";
      out.push(h("span", {class: "ea-badge " + (t ? "warn" : "ok")},
        "plan: model" + (p.tier ? " (" + p.tier + " tier)" : "")));
      if (p.agrees_with_rules === false) out.push(h("span", {class: "ea-badge warn"}, "differs from the rules plan"));
    } else out.push(h("span", {class: "ea-badge warn"}, "plan: rules (model fallback)"));
    if (p.note) out.push(h("span", {class: "ea-muted"}, p.note));
    if (p.label) out.push(h("div", {class: "ea-muted"}, p.label));
    return out;
  }

  function resultCard(res, api, refresh) {
    if (res.status !== "ok") {
      return h("div", {class: "ea-card"},
        h("span", {class: "ea-badge " + (res.status === "refused" ? "bad" : "warn")},
          res.status === "refused" ? "refused" : "can't answer"),
        h("p", {}, res.message));
    }
    const sm = res.summary_model || {};
    const pinBtn = h("button", {onclick: async () => {
      await api("/api/v1/pins", {question: res.question, spec: res.spec});
      refresh();
    }}, "Pin to dashboard");
    const csvBtn = h("button", {onclick: async () => {
      const r = await api("/api/v1/export", {question: res.question, mode: "rules"}, true);
      const a = h("a", {href: URL.createObjectURL(await r.blob()), download: "report.csv"});
      document.body.append(a); a.click(); a.remove();
    }}, "Export CSV");
    return h("div", {class: "ea-card", "data-testid": "result"},
      h("h3", {}, res.title),
      h("div", {}, plannerBadges(res)),
      h("p", {"data-testid": "summary"}, res.summary, " ",
        h("span", {class: "ea-badge " + (res.summary_by === "model" ? "ok" : "")},
          "sentence by " + (res.summary_by === "model" ? "model" + (sm.tier ? " (" + sm.tier + " tier)" : "") : "code")),
        sm.note ? h("span", {class: "ea-muted"}, " " + sm.note) : null),
      chart(res), table(res),
      h("details", {}, h("summary", {}, "SQL that ran (read-only, tenant scoped)"),
        h("pre", {}, res.sql), h("pre", {}, JSON.stringify(res.spec, null, 1))),
      h("div", {class: "ea-row"}, pinBtn, csvBtn));
  }

  function mount(el, opts) {
    if (!document.getElementById("ea-css")) document.head.append(h("style", {id: "ea-css"}, CSS));
    const base = (opts.apiBase || "").replace(/\/$/, "");
    const tok = () => typeof opts.token === "function" ? opts.token() : opts.token;
    async function api(path, body, raw) {
      const r = await fetch(base + path, {method: body ? "POST" : "GET",
        headers: {authorization: "Bearer " + tok(), "content-type": "application/json"},
        body: body ? JSON.stringify(body) : undefined});
      if (raw) return r;
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.detail || r.statusText);
      return j;
    }
    const input = h("input", {type: "text", maxlength: 300, "data-testid": "question",
      placeholder: "Ask about your transfers, e.g. failure rate by rail, last 30 days"});
    const mode = h("select", {"data-testid": "mode", "aria-label": "planner"},
      h("option", {value: "ai"}, "Plan with model"), h("option", {value: "rules"}, "Plan with rules only"));
    mode.value = opts.mode || "ai";
    const go = h("button", {class: "primary", "data-testid": "ask"}, "Ask");
    const out = h("div", {}), pins = h("div", {class: "ea-pins", "data-testid": "pins"});
    const chips = h("div", {class: "ea-row"}, (opts.suggestions || []).map(q =>
      h("button", {class: "ea-chip", onclick: () => { input.value = q; ask(); }}, q)));

    async function refresh() {
      try {
        const list = await api("/api/v1/pins");
        pins.replaceChildren(...list.map(p => {
          const card = h("div", {class: "ea-card"}, h("h3", {}, p.title), h("p", {class: "ea-muted"}, p.summary),
            chart(p), h("button", {onclick: async () => {
              await fetch(base + "/api/v1/pins/" + p.id, {method: "DELETE", headers: {authorization: "Bearer " + tok()}});
              refresh();
            }}, "Remove"));
          return card;
        }));
        pinsHead.textContent = list.length ? "Pinned dashboard (" + list.length + ")" : "";
      } catch (e) { pins.textContent = String(e.message); }
    }
    async function ask() {
      const q = input.value.trim();
      if (!q) return;
      go.disabled = true; out.replaceChildren(h("p", {class: "ea-muted", "data-testid": "busy"}, "Working..."));
      try {
        const res = await api("/api/v1/query", {question: q, mode: mode.value});
        out.replaceChildren(resultCard(res, api, refresh));
      } catch (e) {
        out.replaceChildren(h("div", {class: "ea-card"}, h("span", {class: "ea-badge bad"}, "error"), " " + e.message));
      }
      go.disabled = false;
    }
    go.addEventListener("click", ask);
    input.addEventListener("keydown", e => { if (e.key === "Enter") ask(); });
    const pinsHead = h("h3", {});
    el.replaceChildren(h("div", {class: "ea"}, h("div", {class: "ea-row"}, input, mode, go), chips, out, pinsHead, pins));
    refresh();
    return {ask: q => { input.value = q; return ask(); }, refresh, input};
  }
  window.Analytics = {mount};
})();
