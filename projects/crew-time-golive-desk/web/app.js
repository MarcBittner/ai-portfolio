const $ = (id) => document.getElementById(id);
let S;

function el(tag, props = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
}

async function call(path, body) {
  $("error").hidden = true;
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const out = await res.json().catch(() => ({ detail: "The server did not answer. Try again." }));
  if (!res.ok) {
    $("error").textContent = typeof out.detail === "string" ? out.detail : "That request was not accepted.";
    $("error").hidden = false;
    throw new Error(res.status);
  }
  return out;
}

async function act(path, body) {
  S = await call(path, body);
  render();
}

function render() {
  $("golive").textContent = S.ready ? "Ready to go live" : "Not ready to go live";
  $("golive").className = S.ready ? "tag ok" : "tag";
  $("steps").replaceChildren(...S.steps.map((s) => {
    const li = el("li", {}, el("span", { textContent: `${s.done ? "✅" : "⬜"} ${s.label}` }));
    if (s.manual && !s.done) {
      li.append(el("button", { textContent: "Mark done", disabled: !S.steps[0].done, onclick: () => act("/api/step", { step: s.id }) }));
    }
    return li;
  }));
  $("mapping").replaceChildren(...S.columns.map((col) => {
    const sel = el("select", { name: col }, el("option", { value: "", textContent: "Choose a field" }),
      ...Object.entries(S.fields).map(([value, textContent]) => el("option", { value, textContent })));
    sel.value = S.mapping[col] || "";
    return el("label", {}, col, sel);
  }));
  const issues = S.issues || [];
  $("issues").replaceChildren(...issues.map((i) => {
    const li = el("li", { textContent: i.text });
    if (i.row !== null) {
      li.append(el("button", {
        textContent: `Change to ${i.suggestion}`,
        onclick: () => act("/api/fix", { row: i.row, column: i.column, value: i.suggestion }),
      }));
    }
    return li;
  }));
  if (S.issues && !issues.length) $("issues").append(el("li", { className: "good", textContent: "All 6 employees are clean and ready to import." }));
  const bad = new Set(issues.filter((i) => i.row !== null).map((i) => `${i.row}:${i.column}`));
  $("sheet").replaceChildren(
    el("tr", {}, ...S.columns.map((c) => el("th", { textContent: c }))),
    ...S.rows.map((row, r) => el("tr", {}, ...row.map((v, c) => el("td", { textContent: v, className: bad.has(`${r}:${c}`) ? "bad" : "" })))),
  );
  $("tickets").replaceChildren(el("h2", { textContent: "Questions automated help could not close" }), ...S.tickets.map(ticket));
  $("articles").replaceChildren(...S.articles.map((t) => el("li", { textContent: t })));
  $("feedback").replaceChildren(...(S.feedback.length ? S.feedback : ["Resolve a ticket to add an item."]).map((t) => el("li", { textContent: t })));
}

function ticket(t) {
  const card = el("div", { className: "card", id: t.id },
    el("strong", { textContent: `${t.id} · ${t.subject} ` }),
    el("span", { className: t.resolved ? "tag ok" : "tag", textContent: t.resolved ? "Resolved" : "Open" }),
    el("p", { textContent: `Client asked: “${t.question}” ${t.bot}` }),
    el("ul", {}, ...t.evidence.map((e) => el("li", { textContent: e }))));
  if (!t.resolved) {
    card.append(...t.options.map((o) => el("div", { className: "option" },
      el("button", { textContent: o.label, onclick: () => act(`/api/tickets/${t.id}/resolve`, { option: o.id }) }),
      el("span", { textContent: o.effect }))));
  } else {
    card.append(el("p", { textContent: `Chosen fix: ${t.resolved}` }),
      el("button", {
        textContent: t.published ? "Article published" : "Publish help article",
        disabled: t.published,
        onclick: () => act(`/api/tickets/${t.id}/publish`, {}),
      }));
  }
  return card;
}

document.querySelectorAll("nav [data-tab]").forEach((b) => {
  b.onclick = () => {
    document.querySelectorAll("nav [data-tab]").forEach((x) => x.classList.toggle("on", x === b));
    document.querySelectorAll("main section").forEach((s) => { s.hidden = s.id !== b.dataset.tab; });
  };
});
$("check").onclick = () => act("/api/check", {
  mapping: Object.fromEntries([...$("mapping").querySelectorAll("select")].map((s) => [s.name, s.value])),
});
$("reset").onclick = () => { $("reply").hidden = true; act("/api/reset", {}); };
$("ask").onsubmit = async (e) => {
  e.preventDefault();
  const { article } = await call("/api/ask", { question: $("q").value });
  $("reply").hidden = false;
  $("reply").replaceChildren(
    el("strong", { textContent: article ? article.title : "No article matched" }),
    el("p", { textContent: article ? article.body : "This question would be escalated to a person." }));
};
act("/api/state");
