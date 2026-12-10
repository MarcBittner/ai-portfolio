// One script for both surfaces: the demo page includes it, the browser extension injects it.
(function () {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const CSS = ".ra{font:13px/1.45 system-ui,sans-serif;color:#e6edf3;background:#171e26;border:1px solid #2a3441;border-radius:8px;padding:8px 10px;margin:6px 0;text-align:left}" +
    ".ra button{font:inherit;border-radius:5px;border:1px solid #3b4a5c;background:none;color:#e6edf3;padding:3px 10px;cursor:pointer;margin-left:6px}" +
    ".ra button.ra-yes{background:#58a6ff;border-color:#58a6ff;color:#04111f;font-weight:600}" +
    ".ra .ra-ghost{color:#8b98a8}.ra .ra-ghost b{color:#7ee787;font-weight:600}.ra .ra-card{border-top:1px solid #2a3441;padding:6px 0;display:flex;gap:8px;align-items:center;flex-wrap:wrap}" +
    ".ra .ra-card span.ra-txt{flex:1;min-width:200px}.ra del{color:#f85149}.ra ins{color:#7ee787;text-decoration:none}.ra .ra-kind{font-size:11px;border:1px solid #3b4a5c;border-radius:9px;padding:0 7px;color:#8b98a8}";

  function attach(box, opts) {
    const api = (opts.api || "").replace(/\/$/, ""), surface = opts.surface || "api";
    if (box.dataset.replyAssist) return null;
    box.dataset.replyAssist = "1";
    if (!document.getElementById("ra-css")) {
      const st = document.createElement("style"); st.id = "ra-css"; st.textContent = CSS; document.head.appendChild(st);
    }
    const panel = document.createElement("div");
    panel.className = "ra";
    panel.innerHTML = '<div class="ra-ghost">Start typing. Press Tab to accept a suggestion.</div><div class="ra-edits"></div>';
    box.insertAdjacentElement("afterend", panel);
    const ghost = panel.querySelector(".ra-ghost"), list = panel.querySelector(".ra-edits");
    const call = async (path, body) => {
      const r = await fetch(api + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "request failed");
      return d;
    };
    const changed = () => opts.onChange && opts.onChange();
    const feedback = (id, accepted) => call("/v1/feedback", { id, accepted }).then(changed).catch(() => {});
    let pending = null, edits = [], timer = null, seq = 0;

    function showGhost(d) {
      pending = d && d.completion ? d : null;
      ghost.innerHTML = pending ? `Tab to add: <b>${esc(pending.completion)}</b> <span>(${pending.latency_ms} ms)</span>` : "Start typing. Press Tab to accept a suggestion.";
    }
    async function complete() {
      const mine = ++seq, text = box.value;
      if (!text || box.selectionStart !== text.length) return showGhost(null);
      try { const d = await call("/v1/complete", { text, surface }); if (mine === seq) { showGhost(d); changed(); } } catch (e) { showGhost(null); }
    }
    function accept() {
      const p = pending; showGhost(null);
      box.value += p.completion;
      box.dispatchEvent(new Event("input", { bubbles: true }));
      feedback(p.id, true);
    }
    box.addEventListener("input", () => { showGhost(null); clearTimeout(timer); timer = setTimeout(complete, 150); });
    box.addEventListener("keydown", e => { if (e.key === "Tab" && !e.shiftKey && pending) { e.preventDefault(); accept(); } });

    function draw() {
      list.innerHTML = edits.map((e, i) => `<div class="ra-card"><span class="ra-kind">${esc(e.kind)}</span><span class="ra-txt"><del>${esc(e.original)}</del> → <ins>${esc(e.replacement)}</ins> <span class="ra-ghost">${esc(e.reason)}</span></span><button type="button" class="ra-yes" data-i="${i}">Accept</button><button type="button" data-no="${i}">Dismiss</button></div>`).join("");
      list.querySelectorAll("[data-i]").forEach(b => b.onclick = () => {
        const e = edits.splice(+b.dataset.i, 1)[0], at = box.value.indexOf(e.original);
        if (at >= 0) box.value = box.value.slice(0, at) + e.replacement + box.value.slice(at + e.original.length);
        draw(); feedback(e.id, at >= 0);
      });
      list.querySelectorAll("[data-no]").forEach(b => b.onclick = () => { const e = edits.splice(+b.dataset.no, 1)[0]; draw(); feedback(e.id, false); });
    }
    async function check() {
      const d = await call("/v1/edits", { text: box.value, surface });
      edits = d.edits; draw();
      if (!edits.length) list.innerHTML = '<div class="ra-card">No suggestions: this reply looks fine.</div>';
      changed(); return d;
    }
    async function askModel() {
      const d = await call("/v1/model-edits", { text: box.value, surface });
      const fresh = d.edits.filter(e => !edits.some(o => o.original === e.original));
      edits = edits.concat(fresh); draw(); changed(); return d;
    }
    const reset = () => { edits = []; draw(); showGhost(null); };
    const bar = document.createElement("div");
    if (opts.button) {
      bar.innerHTML = '<button type="button" class="ra-yes">Check reply</button>';
      bar.firstChild.onclick = () => check().catch(e => { list.textContent = e.message; });
      panel.appendChild(bar);
    }
    return { check, askModel, reset };
  }
  window.ReplyAssist = { attach };
})();
