interface Finding { id: string; title: string; verdict: string; lines: { text: string; source: string }[] }
interface Answer { summary: string; findings: Finding[]; calls: { tool: string; arg: string; reply: string }[] }
interface Score { rows: { question: string; got: string; result: string }[]; right: number; heldBack: number; wrong: number }

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const el = (tag: string, text = "", cls = "") => {
  const e = document.createElement(tag);
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
let stage = 1;

async function api<T>(path: string, data?: unknown): Promise<T> {
  $("error").textContent = "";
  try {
    const res = await fetch(path, data ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) } : undefined);
    const out = await res.json();
    if (!res.ok) throw new Error(out.error);
    return out as T;
  } catch (e) {
    $("error").textContent = (e as Error).message;
    throw e;
  }
}

function clear() {
  $("summary").textContent = "";
  $("findings").replaceChildren();
  $("callsBox").hidden = true;
  $("totals").textContent = "";
  $("rows").replaceChildren();
}

async function setStage(n: number) {
  stage = n;
  for (const b of Array.from($("stages").children)) b.setAttribute("aria-pressed", String((b as HTMLElement).dataset.stage === String(n)));
  clear();
  const out = await api<{ tools: { name: string; description: string }[]; skill: string }>("/api/tools", { stage: n });
  if (n !== stage) return;
  $("tools").replaceChildren(...out.tools.map((t) => {
    const li = el("li");
    li.append(el("code", t.name), ` ${t.description}`);
    return li;
  }));
  $("skill").textContent = out.skill;
  $("mcp").textContent = `claude mcp add --transport http patent-desk "${location.origin}/mcp?stage=${n}"`;
}

for (const b of Array.from($("stages").children)) b.addEventListener("click", () => void setStage(Number((b as HTMLElement).dataset.stage)));

const tone: Record<string, string> = { "could still block": "block", "cannot block": "clear", "not determined": "open" };

async function run() {
  clear();
  $("summary").textContent = "Asking...";
  try {
    const a = await api<Answer>("/api/ask", { question: $<HTMLInputElement>("question").value, stage, fault: $<HTMLSelectElement>("fault").value });
    $("summary").textContent = a.summary;
    $("findings").replaceChildren(...a.findings.map((f) => {
      const box = el("div", "", `finding ${tone[f.verdict]}`);
      const list = el("ul");
      list.append(...f.lines.map((l) => {
        const li = el("li", `${l.text} `);
        li.append(el("span", l.source === "none" ? "[no source]" : `[${l.source}]`, "src"));
        return li;
      }));
      box.append(el("h3", `${f.id} · ${f.title}`), el("span", f.verdict, "tag"), list);
      return box;
    }));
    $("calls").replaceChildren(...a.calls.map((c) => {
      const li = el("li");
      li.append(el("code", `${c.tool}(${c.arg})`), el("div", c.reply, "src"));
      return li;
    }));
    $("callsBox").hidden = !a.calls.length;
  } catch { $("summary").textContent = ""; }
}

$("askForm").addEventListener("submit", (ev) => { ev.preventDefault(); void run(); });
for (const b of Array.from(document.querySelectorAll<HTMLButtonElement>(".example"))) {
  b.addEventListener("click", () => { $<HTMLInputElement>("question").value = b.textContent ?? ""; void run(); });
}

$("checkForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("checked").replaceChildren();
  const out = await api<{ sentences: { sentence: string; result: string; reason: string }[] }>("/api/check", { draft: $<HTMLTextAreaElement>("draft").value });
  $("checked").replaceChildren(...out.sentences.map((s) => {
    const li = el("li", "", s.result.replace(" ", "-"));
    li.append(el("div", s.sentence), el("strong", s.result), ` · ${s.reason}`);
    return li;
  }));
});

$("score").addEventListener("click", async () => {
  const button = $<HTMLButtonElement>("score");
  button.disabled = true;
  try {
    const out = await api<{ v1: Score; v2: Score }>("/api/evaluate", { stage });
    const line = (name: string, s: Score) => `${name}: ${s.right} right, ${s.heldBack} held back, ${s.wrong} wrong.`;
    $("totals").textContent = `${line("v1", out.v1)} ${line("v2", out.v2)}`;
    $("rows").replaceChildren(...out.v2.rows.map((r, i) => {
      const old = out.v1.rows[i];
      const li = el("li", "", r.result.replace(" ", "-"));
      li.append(el("div", r.question), `v1: ${old.got} (${old.result}) · v2: ${r.got} (${r.result})`);
      return li;
    }));
  } finally {
    button.disabled = false;
  }
});

const TOUR: [string, string][] = [
  ["sStage", "Start with search only. Then press Add legal status: the new tool appears in the list."],
  ["sAsk", "Press Ask. Compare the answer before and after you add the register, then make the source misbehave."],
  ["sSource", "These are the gaps in the new source: a code nobody mapped, dates that could be read two ways."],
  ["sCheck", "Press Check draft. Each sentence is compared with the records, whoever wrote it."],
  ["sScore", "Press Run 8 questions to see which wrong answers the second set of rules removed."],
];
let step = 0;

function show(n: number) {
  step = n;
  document.querySelectorAll(".card.on").forEach((c) => c.classList.remove("on"));
  const open = n >= 0 && n < TOUR.length;
  $("tour").hidden = !open;
  if (!open) return;
  const [id, text] = TOUR[n];
  $("tourText").textContent = `${n + 1} of ${TOUR.length}. ${text}`;
  $<HTMLButtonElement>("tourBack").disabled = n === 0;
  $("tourNext").textContent = n === TOUR.length - 1 ? "Finish" : "Next";
  $(id).classList.add("on");
  $(id).scrollIntoView({ behavior: "smooth", block: "start" });
}

$("tourStart").addEventListener("click", () => show(0));
$("tourBack").addEventListener("click", () => show(step - 1));
$("tourNext").addEventListener("click", () => show(step + 1));
$("tourClose").addEventListener("click", () => show(-1));

// First, before any await: a late reset would undo a stage the visitor has already picked.
void setStage(1);
const src = await api<{ records: number; fields: { name: string; present: number; mapped: boolean }[]; unmappedCodes: string[]; uncertainDates: string[]; sample: unknown }>("/api/source");
$("fields").replaceChildren(...src.fields.map((f) => {
  const tr = el("tr");
  tr.append(el("td", f.name), el("td", `${f.present} of ${src.records}`), el("td", f.mapped ? "yes" : "not yet"));
  return tr;
}));
$("gaps").replaceChildren(
  el("li", `Status codes not mapped yet: ${src.unmappedCodes.join(", ")}`),
  el("li", `Dates whose day and month order is not certain: ${src.uncertainDates.join(", ")}`),
  el("li", "Patents with no register entry are reported as unknown."),
);
$("sample").textContent = JSON.stringify(src.sample, null, 2);
export {};
