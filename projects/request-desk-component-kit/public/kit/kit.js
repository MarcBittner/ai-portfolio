const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

class KitBadge extends HTMLElement {
  static observedAttributes = ["value"];
  attributeChangedCallback() { this.render(); }
  connectedCallback() { this.render(); }
  render() {
    const v = this.getAttribute("value") || "";
    this.className = `kit-badge kit-${v.replace(/_/g, "-")}`;
    this.textContent = v.replace(/_/g, " ");
  }
}

class KitTable extends HTMLElement {
  #columns = [];
  #rows = [];
  #page = { page: 1, size: 10, total: 0 };
  set columns(v) { this.#columns = v; this.render(); }
  set rows(v) { this.#rows = v; this.render(); }
  set page(v) { this.#page = v; this.render(); }
  connectedCallback() {
    this.addEventListener("click", (e) => {
      const pg = e.target.closest("[data-page]");
      if (pg && !pg.disabled) return this.dispatchEvent(new CustomEvent("page-change", { detail: Number(pg.dataset.page), bubbles: true }));
      const tr = e.target.closest("tr[data-id]");
      if (tr) this.dispatchEvent(new CustomEvent("row-select", { detail: tr.dataset.id, bubbles: true }));
    });
    this.render();
  }
  render() {
    const { page, size, total } = this.#page;
    const last = Math.max(1, Math.ceil(total / size));
    const head = this.#columns.map((c) => `<th>${esc(c.label)}</th>`).join("");
    const body = this.#rows.length
      ? this.#rows.map((r) => `<tr data-id="${esc(r.id)}">${this.#columns.map((c) => `<td>${c.badge ? `<kit-badge value="${esc(r[c.key])}"></kit-badge>` : esc(r[c.key] ?? "")}</td>`).join("")}</tr>`).join("")
      : `<tr><td colspan="${this.#columns.length}" class="kit-empty">Nothing matches.</td></tr>`;
    this.innerHTML = `<table class="kit-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>
      <div class="kit-pager"><button data-page="${page - 1}" ${page <= 1 ? "disabled" : ""}>Previous</button>
      <span>Page ${page} of ${last} · ${total} total</span><button data-page="${page + 1}" ${page >= last ? "disabled" : ""}>Next</button></div>`;
  }
}

class KitForm extends HTMLElement {
  #fields = [];
  set fields(v) { this.#fields = v; this.render(); }
  set errors(v) {
    this.querySelectorAll(".kit-error").forEach((n) => n.remove());
    if (v && v.length) this.querySelector("form").insertAdjacentHTML("afterbegin", `<ul class="kit-error">${v.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>`);
  }
  connectedCallback() { this.render(); }
  render() {
    const f = this.#fields.map((x) => {
      const id = `f-${x.name}`;
      if (x.type === "select") return `<label for="${id}">${esc(x.label)}<select id="${id}" name="${x.name}">${x.options.map((o) => `<option>${esc(o)}</option>`).join("")}</select></label>`;
      if (x.type === "checkbox") return `<label class="kit-check"><input type="checkbox" id="${id}" name="${x.name}"> ${esc(x.label)}</label>`;
      if (x.type === "textarea") return `<label for="${id}">${esc(x.label)}<textarea id="${id}" name="${x.name}" rows="3"></textarea></label>`;
      return `<label for="${id}">${esc(x.label)}<input id="${id}" name="${x.name}"></label>`;
    }).join("");
    this.innerHTML = `<form class="kit-form">${f}<button type="submit">${esc(this.getAttribute("submit-label") || "Submit")}</button></form>`;
    this.querySelector("form").addEventListener("submit", (e) => {
      e.preventDefault();
      const out = {};
      for (const x of this.#fields) {
        const el = this.querySelector(`[name="${x.name}"]`);
        out[x.name] = x.type === "checkbox" ? el.checked : el.value;
      }
      this.dispatchEvent(new CustomEvent("kit-submit", { detail: out, bubbles: true }));
    });
  }
  reset() { this.querySelector("form")?.reset(); }
}

class KitToast extends HTMLElement {
  show(message, tone = "ok") {
    this.setAttribute("role", "status");
    this.className = `kit-toast kit-toast-${tone}`;
    this.textContent = message;
    clearTimeout(this._t);
    this._t = setTimeout(() => { this.textContent = ""; this.className = "kit-toast"; }, 5000);
  }
}

for (const [name, cls] of [["kit-badge", KitBadge], ["kit-table", KitTable], ["kit-form", KitForm], ["kit-toast", KitToast]]) {
  if (!customElements.get(name)) customElements.define(name, cls);
}
