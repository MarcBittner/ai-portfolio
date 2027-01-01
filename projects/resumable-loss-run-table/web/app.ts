interface Step {
  position: number; insurer: string; status: string; reader: string; source: string; tokensIn: number; tokensOut: number;
  cents: number; seconds: number; tries: number; takenOver: boolean; readAgain: boolean; note: string | null;
}
interface Claim { claim: string; status: string; paid: number; held: number | null; byPerson: boolean; page: string; line: number; valued: string; block: { n: number; text: string }[]; older: { page: string; valued: string }[] }
interface Row { year: number; insurer: string; claims: Claim[]; statement?: { page: string; line: number; text: string }; paid: number; held: number; total: number; waiting: number }
interface Run {
  id: string; state: "queued" | "running" | "stopped" | "done"; threshold: number; trace: Step[]; cents: number; sentence: string | null;
  table: { rows: Row[]; total: { claims: number; paid: number; held: number; total: number; waiting: number }; waiting: { claim: string; page: string; year: number; insurer: string }[] } | null;
  wrong: { year: number; insurer: string; field: string; got: number; right: number }[];
  packet: { facts: { claim: string; page: number; line: number; paid: number; held: number | null }[]; open: number[]; tokens: number; historyTokens: number } | null;
  stops: { after: number; reading: number | null }[];
}
interface Info {
  thresholds: number[]; defaultThreshold: number; gateway: boolean; recorded: string;
  pages: { position: number; insurer: string; scan: boolean; text: string }[];
  readers: { id: string; label: string; priceIn: number; priceOut: number; right: number; rightValues: number; wrongValues: number; kinds: { insurer: string; right: number; total: number; points: number }[] }[];
  release: { insurer: string; allowed: boolean; now: number; next: number; evidence?: { line: string; what: string } }[];
  routes: Record<string, { kinds: { insurer: string; large: boolean }[]; smallPages: number; testPagesToLarge: number; needless: number }>;
  run: Run | null;
}

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
type Child = Node | string | null | false | undefined;
function h<K extends keyof HTMLElementTagNameMap>(tag: K, props: Record<string, unknown> = {}, ...children: Child[]): HTMLElementTagNameMap[K] {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children.filter((c): c is Node | string => !!c || c === ""));
  return el;
}
const money = (n: number) => `$${n.toLocaleString("en-US")}`;
const usd = (d: string) => `${d.slice(5, 7)}/${d.slice(8)}/${d.slice(0, 4)}`;

const count = (n: number) => `${n} wrong ${n === 1 ? "figure" : "figures"}`;

let info: Info;
let run: Run | null = null;
let previous: { threshold: number; cents: number; wrong: number } | null = null;
let timer = 0;
let shown = "";
const score = $<HTMLSelectElement>("score");
const go = $<HTMLButtonElement>("go");

async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data as T;
}

const fail = (error: unknown) => {
  $("status").textContent = error instanceof Error ? error.message : "The page could not reach the server.";
  $("status").className = "error";
};

function plan() {
  const r = info.routes[score.value];
  const small = r.kinds.filter((k) => !k.large).map((k) => k.insurer);
  const later = run?.state === "done" && run.threshold !== Number(score.value) ? " Press Build the table to use this score."
    : run && run.state !== "done" ? " The score is fixed until this table is finished." : "";
  $("plan").textContent = `At ${score.value}: ${r.smallPages} of 11 pages go to the cheaper model${small.length ? ` (${small.join(", ")})` : ""}, ${11 - r.smallPages} to the larger, costlier one.${later}`;
}

function sheet(title: string, ...body: Child[]) {
  $("sheettitle").textContent = title;
  $("sheetbody").replaceChildren(...body.filter((c): c is Node | string => !!c));
  $("sheet").hidden = false;
}

const pageOf = (id: string) => info.pages[["p01", "p02", "p03", "p04", "p05", "p06", "p07", "p11", "p08", "p09", "p10"].indexOf(id)];
const excerpt = (lines: { n: number; text: string }[], mark: number) =>
  h("pre", {}, ...lines.map((l) => h(l.n === mark ? ("mark" as const) : ("span" as const), {}, `${String(l.n).padStart(2)}  ${l.text}\n`)));

// The page's own column headings, where it prints any.
const columns = (text: string) =>
  text.split("\n").map((line, i) => ({ n: i + 1, text: line })).filter((l) => /^(CLAIM NO|Claim +Loss|REF )/.test(l.text));

function showLines(title: string, rows: Row[]) {
  const parts: Child[] = [];
  for (const row of rows) {
    if (row.statement) {
      const p = pageOf(row.statement.page);
      parts.push(h("p", {}, `Page ${p.position}, ${row.insurer}, ${row.year}: the insurer states there were no claims.`),
        excerpt([{ n: row.statement.line, text: row.statement.text }], row.statement.line));
    }
    for (const c of row.claims) {
      const p = pageOf(c.page);
      const older = c.older.map((o) => `page ${pageOf(o.page).position} (valued ${usd(o.valued)})`).join(", ");
      parts.push(
        h("p", {}, h("b", {}, c.claim), ` paid ${money(c.paid)}, held ${c.held === null ? "not yet known" : money(c.held)}${c.byPerson ? " (typed by a person)" : ""}. Page ${p.position}, ${row.insurer}, valued ${usd(c.valued)}, line ${c.line}.`,
          older ? ` The older list on ${older} is not counted.` : ""),
        excerpt([...columns(p.text), ...c.block], c.line));
    }
  }
  sheet(title, ...parts);
}

const figure = (text: string, title: string, rows: Row[]) =>
  h("button", { className: "fig", type: "button", onclick: () => showLines(title, rows) }, text);

function drawTable(r: Run) {
  const t = r.table!;
  const wrong = (row: Row, field: string) => r.wrong.some((w) => w.year === row.year && w.insurer === row.insurer && w.field === field);
  const head = h("tr", {}, ...["Year", "Insurer", "Claims", "Paid", "Still held (reserve)", "Total"].map((x, i) => h("th", { className: i < 2 ? "text" : "" }, x)));
  const body: HTMLTableRowElement[] = [];
  const line = (cls: string, year: string, name: string, rows: Row[], sum: { claims: number; paid: number; held: number; total: number; waiting: number }, mark?: Row) => {
    const label = `${year} ${name}`.trim();
    const cell = (text: string, what: string, field?: string) =>
      h("td", { className: mark && field && wrong(mark, field) ? "wrong" : "" }, figure(text, `${label}: ${what}`, rows));
    const open = sum.waiting ? " *" : "";
    body.push(h("tr", { className: cls }, h("td", { className: "text" }, year), h("td", { className: "text" }, name),
      cell(String(sum.claims), "claims", "claims"), cell(money(sum.paid), "paid", "paid"),
      cell(money(sum.held) + open, "still held", "held"), cell(money(sum.total) + open, "total")));
  };
  const sumOf = (rows: Row[]) => rows.reduce((s, x) => ({ claims: s.claims + x.claims.length, paid: s.paid + x.paid, held: s.held + x.held, total: s.total + x.total, waiting: s.waiting + x.waiting }), { claims: 0, paid: 0, held: 0, total: 0, waiting: 0 });
  for (const year of [...new Set(t.rows.map((x) => x.year))]) {
    const rows = t.rows.filter((x) => x.year === year);
    for (const row of rows) line("", String(year), row.insurer, [row], sumOf([row]), row);
    if (rows.length > 1) line("sum", String(year), "All insurers", rows, sumOf(rows));
  }
  line("sum", "2022 to 2026", "All", t.rows, t.total);
  $("table").replaceChildren(h("thead", {}, head), h("tbody", {}, ...body));
}

function drawNotes(r: Run) {
  const notes: Child[] = [];
  for (const w of r.table!.waiting) {
    const p = pageOf(w.page);
    const input = h("input", { type: "number", min: "0", max: "10000000", step: "1", required: true, id: "figure" });
    const form = h("form", {}, h("label", { htmlFor: "figure" }, "The reserve, as confirmed with the insurer, in dollars:"), input,
      h("button", { type: "submit" }, "Use this figure"));
    form.onsubmit = (e) => {
      e.preventDefault();
      api<Run>("POST", `/api/runs/${r.id}/review`, { claim: w.claim, value: Number(input.value) }).then(show, fail);
    };
    notes.push(h("div", { className: "note" },
      h("b", {}, `One figure waits for a person. `), `Page ${p.position} is a scan and the reserve of ${w.claim} cannot be read. The rest of the table is built; totals marked * leave this figure out. `,
      h("button", { className: "link", type: "button", onclick: () => sheet(`Page ${p.position}: ${p.insurer}`, h("pre", {}, p.text)) }, "See the scan's text"), form));
  }
  if (r.wrong.length) {
    notes.push(h("div", { className: "note" },
      h("b", {}, `${r.wrong.length} ${r.wrong.length === 1 ? "figure is" : "figures are"} wrong at this score (marked red). `),
      ...r.wrong.map((w) => h("div", {}, `${w.insurer} ${w.year}, ${w.field === "held" ? "still held" : w.field}: the table says ${money(w.got)}, the right figure is ${money(w.right)}.`)),
      h("div", { className: "small" }, "This is known only because the pages are made up and their right values were written first.")));
  }
  $("notes").replaceChildren(...(notes as Node[]));
}

function drawHow(r: Run) {
  const route = info.routes[String(r.threshold)];
  const row = (cells: Child[], tag: "td" | "th" = "td", text = [0]) => h("tr", {}, ...cells.map((c, i) => h(tag, { className: i === 0 || i > 6 ? "text" : "" }, c)));
  const how = (s: Step) =>
    [s.takenOver ? "taken over" : r.stops.length ? "read by the new process" : "read",
      s.readAgain ? "done again after the stop" : "", s.tries > 1 && !s.readAgain ? "more than one call" : "",
      s.source === "live" ? "live answer" : "recorded answer", s.note ? `check: ${s.note}` : ""].filter(Boolean).join("; ");
  const trace = h("table", {}, h("thead", {}, row(["Page", "Model", "Tokens in", "Tokens out", "Cents", "Seconds", "Tries", "Taken over or done again"], "th", [0, 1, 7])),
    h("tbody", {}, ...r.trace.map((s) => row([`${s.position}. ${s.insurer}`, s.reader.replace(/Claude \w+ [\d.]+ \((\w+)\)(?:, instructions (v\d))?/, "$1 $2").trim(), s.tokensIn.toLocaleString("en-US"),
      s.tokensOut.toLocaleString("en-US"), s.cents.toFixed(3), s.seconds.toFixed(1), String(s.tries), how(s)], "td", [0, 1, 7]))));

  const parts: Child[] = [h("h3", {}, "Each step"), h("div", { className: "scroll" }, trace)];

  parts.push(h("h3", {}, "What the new process was handed"));
  if (r.packet) {
    const p = r.packet;
    parts.push(h("p", {}, `No chat history. ${p.facts.length} facts, each with its page and line, and the list of open pages (${p.open.join(", ") || "none"}). About ${p.tokens.toLocaleString("en-US")} tokens, against ${p.historyTokens.toLocaleString("en-US")} for the whole history of pages and answers up to then (both estimated at 4 characters a token).`),
      h("pre", {}, p.facts.slice(0, 4).map((f) => `${f.claim}  page ${f.page}, line ${f.line}: paid ${f.paid}, held ${f.held ?? "unreadable"}`).join("\n") + (p.facts.length > 4 ? `\n... and ${p.facts.length - 4} more` : "")));
  } else parts.push(h("p", {}, r.stops.length ? "The stop came before any page was finished, so there was nothing to hand over." : "Nothing: this table was built without a stop."));

  const [large, now, next] = info.readers;
  parts.push(h("h3", {}, "The check on the new version of the cheaper model"),
    h("p", {}, `Instructions v2 get ${next.right} of 100 test pages right, v1 gets ${now.right}. A new version may read a kind of page only if it does no worse on that kind.`),
    ...info.release.map((x) => h("div", {}, h("p", {}, h("b", {}, `${x.insurer}: `), x.allowed ? `allowed (${x.now} before, ${x.next} now, of 100).` : `stopped for these pages only (${x.now} before, ${x.next} now, of 100). They stay with v1.`),
      x.evidence ? h("div", {}, h("p", {}, "The page that gave it away:"), h("pre", {}, x.evidence.line), h("p", {}, `${x.evidence.what}.`)) : null)));

  parts.push(h("h3", {}, "The count on 100 made-up test pages"),
    h("div", { className: "scroll" }, h("table", {},
      h("thead", {}, row(["Reader", ...large.kinds.map((k) => k.insurer.split(" ")[0]), "All pages", "Right / wrong values"], "th")),
      h("tbody", {}, ...info.readers.map((x) => row([x.label.replace("Claude ", ""), ...x.kinds.map((k) => `${k.right}/${k.total}`), `${x.right}/100`, `${x.rightValues} / ${x.wrongValues}`]))))),
    h("p", {}, route.testPagesToLarge
      ? `At a score of ${r.threshold}, the kinds given to the large model make up ${route.testPagesToLarge} test pages. The cheaper model read ${route.needless} of them right: sent to the large model without need.`
      : `At a score of ${r.threshold}, no kind of page is given to the large model.`),
    h("p", { className: "small" }, `Answers are ${info.gateway ? "live where the model answered and passed the check, otherwise " : ""}recorded answers of two Claude models, made on ${info.recorded}, each page shown after half the time the call took. Tokens are those each recorded call reported. Cents are calculated from the list price per million tokens: ${large.priceIn} in and ${large.priceOut} out (large), ${now.priceIn} in and ${now.priceOut} out (cheaper). Seconds are the recorded call times added up.`));
  $("howbody").replaceChildren(...(parts as Node[]));
}

function draw() {
  const r = run;
  const state = r?.state;
  go.textContent = state === "queued" || state === "running" ? "Stop it now" : state === "stopped" ? "Go on" : "Build the table";
  go.disabled = false;
  score.disabled = !!state && state !== "done";
  score.title = score.disabled ? "The score is fixed while a table is being built. Press Reset sample data to start over." : "";
  const done = r?.trace.filter((s) => s.status === "done").length ?? 0;
  $("status").className = "";
  $("status").textContent =
    state === "queued" ? "Waiting: another visitor's table is being built. Yours starts next."
    : state === "running" ? `Reading. ${done} of 11 pages are finished.${r!.stops.length ? " A new process is at work; finished pages are not read again." : ""}`
    : state === "stopped" ? `Stopped. The worker process is gone. ${done} of 11 pages are finished and saved${r!.stops.at(-1)?.reading ? `; page ${r!.stops.at(-1)!.reading} was being read and will be read again` : ""}.`
    : "";
  $("pages").replaceChildren(...info.pages.map((p, i) => {
    const s = r?.trace[i];
    const label = `${p.position}. ${p.insurer.split(" ")[0]}${p.scan ? " (scan)" : ""}${s?.status === "done" ? " ✓" : s?.status === "reading" ? " …" : ""}`;
    return h("li", {}, h("button", { type: "button", className: s?.status ?? "", title: "See this page", onclick: () => sheet(`Page ${p.position}: ${p.insurer}`, h("pre", {}, p.text)) }, label));
  }));
  $("result").hidden = !r?.table;
  if (r?.table && r.state === "done") {
    $("sentence").textContent = r.sentence;
    $("before").textContent = previous && previous.threshold !== r.threshold
      ? `Your run before this one, at a score of ${previous.threshold}: ${previous.cents.toFixed(2)} cents and ${count(previous.wrong)}. This one: ${r.cents.toFixed(2)} cents and ${count(r.wrong.length)}.` : "";
    const key = `${r.id} ${JSON.stringify(r.table.total)}`;
    if (key !== shown) {
      shown = key;
      drawTable(r);
      drawNotes(r);
      drawHow(r);
    }
  }
  plan();
}

function show(next: Run) {
  run = next;
  draw();
  clearTimeout(timer);
  if (next.state === "queued" || next.state === "running") timer = window.setTimeout(poll, 250);
}

function poll() {
  if (run) api<Run>("GET", `/api/runs/${run.id}`).then((r) => {
    if (r.id === run?.id && (run.state === "queued" || run.state === "running")) show(r);
  }, fail);
}

go.onclick = async () => {
  go.disabled = true;
  $("sheet").hidden = true;
  clearTimeout(timer);
  try {
    if (run?.state === "queued" || run?.state === "running") show(await api<Run>("POST", `/api/runs/${run.id}/stop`));
    else if (run?.state === "stopped") show(await api<Run>("POST", `/api/runs/${run.id}/go`));
    else {
      if (run) previous = { threshold: run.threshold, cents: run.cents, wrong: run.wrong.length };
      const { id } = await api<{ id: string }>("POST", "/api/runs", { threshold: Number(score.value) });
      show(await api<Run>("GET", `/api/runs/${id}`));
      $("status").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  } catch (error) {
    go.disabled = false;
    fail(error);
  }
};

$("reset").onclick = async () => {
  clearTimeout(timer);
  try {
    await api("POST", "/api/reset");
    run = previous = null;
    shown = "";
    score.value = String(info.defaultThreshold);
    $("sheet").hidden = $("tourcard").hidden = true;
    $<HTMLDetailsElement>("how").open = false;
    draw();
    window.scrollTo(0, 0);
  } catch (error) {
    fail(error);
  }
};

const TOUR = [
  "1 of 4. Press Build the table. Eleven pages are read one at a time.",
  "2 of 4. While it reads, press Stop it now, then Go on. The work goes on from the last finished page.",
  "3 of 4. Click any figure in the table to see the lines of the page it came from.",
  "4 of 4. Set the score to 90 and build again: more pages go to the cheaper model. See what it saves and what goes wrong.",
];
let step = 0;
const tourStep = (n: number) => {
  step = n;
  $("tourtext").textContent = TOUR[n];
  $("tournext").textContent = n === TOUR.length - 1 ? "Close" : "Next";
  $("tourcard").hidden = false;
};
$("tour").onclick = () => tourStep(0);
$("tournext").onclick = () => (step === TOUR.length - 1 ? ($("tourcard").hidden = true) : tourStep(step + 1));
$("sheetclose").onclick = () => ($("sheet").hidden = true);
score.onchange = () => plan();

api<Info>("GET", "/api/start").then((data) => {
  info = data;
  score.replaceChildren(...info.thresholds.map((t) => h("option", { value: String(t) }, String(t))));
  score.value = String(data.run?.threshold ?? info.defaultThreshold);
  if (data.run) show(data.run);
  else draw();
}, fail);
