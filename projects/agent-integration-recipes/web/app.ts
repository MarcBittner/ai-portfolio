interface Recipe { id: string; title: string; ask: string; tools: string[]; snippet: string }
interface Row { title: string; runs: number; copies: number; expired: number; rate_limited: number; reconnect: number }
interface Insights { board: Row[]; notes: string[] }
interface Call { tool: string; args: Record<string, string>; ok: boolean; reply: string; steps: { kind: string; text: string }[] }

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const el = (tag: string, text = "", cls = "") => {
  const e = document.createElement(tag);
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
};

const workspace = localStorage.getItem("workspace") ?? crypto.randomUUID();
localStorage.setItem("workspace", workspace);

const PROVIDER_OF: Record<string, string> = { list_issues: "tracker", get_ticket: "helpdesk", get_account: "crm", add_account_note: "crm", post_message: "chat" };
let recipes: Recipe[] = [];
let providers: Record<string, { label: string }> = {};
let current: Recipe;

async function api<T>(path: string, data?: unknown): Promise<T> {
  $("error").textContent = "";
  try {
    const res = await fetch(path, {
      method: data ? "POST" : "GET",
      headers: { "x-workspace": workspace, "x-origin": location.origin, "content-type": "application/json" },
      body: data ? JSON.stringify(data) : undefined,
    });
    const out = await res.json();
    if (!res.ok) throw new Error(out.error);
    return out as T;
  } catch (e) {
    $("error").textContent = (e as Error).message;
    throw e;
  }
}

function insights(i: Insights) {
  $("board").replaceChildren(...i.board.map((r) => {
    const tr = el("tr");
    tr.append(...[r.title, r.runs, r.copies, r.expired, r.rate_limited, r.reconnect].map((v) => el("td", String(v))));
    return tr;
  }));
  $("notes").replaceChildren(...i.notes.map((n) => el("li", n)));
}

function choose(r: Recipe) {
  current = r;
  for (const b of Array.from($("recipes").children)) b.setAttribute("aria-pressed", String((b as HTMLElement).dataset.id === r.id));
  $("ask").textContent = `"${r.ask}"`;
  const used = [...new Set(r.tools.map((t) => PROVIDER_OF[t]))];
  $("provider").replaceChildren(...used.map((p) => new Option(providers[p].label, p)));
  $("code").textContent = r.snippet;
  $("post").hidden = true;
  $("trace").replaceChildren();
  $("outcome").textContent = "";
  $("copied").textContent = "";
}

$("matchForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("matched").textContent = "Matching...";
  try {
    const m = await api<{ recipe: string | null; by: string } & Insights>("/api/match", { text: $<HTMLInputElement>("request").value });
    insights(m);
    const hit = recipes.find((r) => r.id === m.recipe);
    if (hit) choose(hit);
    $("matched").textContent = hit
      ? `Matched "${hit.title}" by ${m.by}.`
      : `No recipe does that yet (checked by ${m.by}). It is now counted in the notes below.`;
  } catch { $("matched").textContent = ""; }
});

$("run").addEventListener("click", async () => {
  const button = $<HTMLButtonElement>("run");
  button.disabled = true;
  $("post").hidden = true;
  $("trace").replaceChildren();
  $("outcome").textContent = "Running...";
  try {
    const checked = (id: string) => $<HTMLInputElement>(id).checked;
    const out = await api<{ ok: boolean; outcome: string; calls: Call[] } & Insights>("/api/run", {
      recipe: current.id, provider: $<HTMLSelectElement>("provider").value,
      expired: checked("expired"), rateLimited: checked("rateLimited"), revoked: checked("revoked"),
    });
    $("trace").replaceChildren(...out.calls.map((c) => {
      const li = el("li");
      const steps = el("ul");
      steps.append(...c.steps.map((s) => el("li", s.text, s.kind)));
      li.append(el("code", `${c.tool}(${JSON.stringify(c.args)})`), steps);
      return li;
    }));
    $("outcome").textContent = out.ok ? `Done. ${out.outcome}` : `Stopped. ${out.outcome}`;
    $("outcome").className = out.ok ? "" : "bad";
    insights(out);
  } catch { $("outcome").textContent = ""; }
  button.disabled = false;
});

$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(current.snippet);
    $("copied").textContent = "Copied. It runs against your own sample workspace here.";
  } catch {
    $("copied").textContent = "Your browser blocked the clipboard. Select the code below.";
  }
  insights(await api<Insights>("/api/copy", { recipe: current.id }));
});

$("write").addEventListener("click", async () => {
  const out = await api<{ markdown: string }>("/api/writeup", { recipe: current.id });
  $("post").textContent = out.markdown;
  $("post").hidden = false;
});

const state = await api<{ providers: typeof providers; recipes: Recipe[] } & Insights>("/api/state");
providers = state.providers;
recipes = state.recipes;
$("recipes").replaceChildren(...recipes.map((r) => {
  const b = el("button", r.title) as HTMLButtonElement;
  b.type = "button";
  b.dataset.id = r.id;
  b.addEventListener("click", () => choose(r));
  return b;
}));
choose(recipes[0]);
insights(state);
export {};
