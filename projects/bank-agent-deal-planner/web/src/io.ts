import { CHANNELS, FACTS, JOBS, checkFlow, plan, standing, wayIn } from "./engine";
import type { Assumptions, Channel, Deal, Job, Market, Step } from "./engine";

export const usd = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;

export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  const src = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (quoted) {
      if (c === '"' && src[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; } else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; } else cell += c;
  }
  if (quoted) throw new Error("A quoted cell is never closed.");
  row.push(cell); rows.push(row);
  return rows.map((r) => r.map((x) => x.trim())).filter((r) => r.some(Boolean));
}

const MARKETS: Record<string, Market> = { us: "US", uk: "UK", eu: "EU", other: "Other" };
const FLAGS = ["consent", "disclosed", "person", "fallback"] as const;

export function parseFlow(text: string): Step[] {
  const parts = text.split(";").map((x) => x.trim()).filter(Boolean);
  if (!parts.length) throw new Error("the flow is empty");
  if (parts.length > 12) throw new Error("the flow has more than 12 steps");
  return parts.map((p, i) => {
    const [channel, direction, by, job, ...rest] = p.toLowerCase().split(/\s+/);
    if (!Object.hasOwn(CHANNELS, channel)) throw new Error(`"${channel}" is no channel; use ${Object.keys(CHANNELS).join(", ")}`);
    if (direction !== "out" && direction !== "in") throw new Error(`step ${i + 1} needs out or in after the channel`);
    if (by !== "ai" && by !== "person" && by !== "system") throw new Error(`step ${i + 1} needs ai, person or system`);
    if (!job || !Object.hasOwn(JOBS, job)) throw new Error(`"${job ?? ""}" is no job; use ${Object.keys(JOBS).join(", ")}`);
    const odd = rest.find((f) => !(FLAGS as readonly string[]).includes(f));
    if (odd) throw new Error(`"${odd}" is no flag; use ${FLAGS.join(", ")}`);
    const has = (f: string) => rest.includes(f);
    return { id: `s${i + 1}`, label: JOBS[job as Job], channel: channel as Channel, direction, by, job: job as Job, consent: has("consent"), disclosed: has("disclosed"), person: has("person"), fallback: has("fallback") };
  });
}

export const LIMITS: Record<string, [number, number, string]> = {
  value: [1, 1_000_000_000, "Contract value a year"], now: [0, 100, "Win chance without help"], helped: [0, 100, "Win chance with help"],
  hours: [0.5, 80, "Hours asked"], decision: [1, 26, "Decision week"], start: [0, 104, "Promised start week"],
};

export function readNumber(key: string, text: string): number {
  const [min, max, name] = LIMITS[key];
  const n = Number(text.replace(/[$,%\s]/g, ""));
  if (!text.trim() || !Number.isFinite(n) || n < min || n > max) throw new Error(`${name}: enter a number from ${min.toLocaleString("en-US")} to ${max.toLocaleString("en-US")}.`);
  if ((key === "decision" || key === "start") && !Number.isInteger(n)) throw new Error(`${name}: enter a whole week.`);
  if (key === "hours" && !Number.isInteger(n * 2)) throw new Error(`${name}: use steps of half an hour.`);
  return n;
}

export function parseDeals(text: string): { deals: Deal[]; problems: string[] } {
  const [head, ...rows] = parseCsv(text);
  const cols = (head ?? []).map((x) => x.toLowerCase());
  const need = ["name", "region", "market", "value", "now", "helped", "hours", "decision", "start", "flow"];
  const lacking = need.filter((n) => !cols.includes(n));
  if (lacking.length) throw new Error(`The first line must name the columns ${need.join(", ")}. Missing: ${lacking.join(", ")}.`);
  const deals: Deal[] = [], problems: string[] = [];
  rows.forEach((r, i) => {
    const get = (k: string) => r[cols.indexOf(k)] ?? "";
    try {
      const name = get("name").slice(0, 80);
      if (!name) throw new Error("the name is empty");
      const market = MARKETS[get("market").toLowerCase()];
      if (!market) throw new Error(`"${get("market")}" is no market; use US, UK, EU or Other`);
      const n = Object.fromEntries(Object.keys(LIMITS).map((k) => [k, readNumber(k, get(k))])) as Pick<Deal, "value" | "now" | "helped" | "hours" | "decision" | "start">;
      const yes = (k: string) => /^(yes|y|true|1)$/i.test(get(k));
      deals.push({ id: `own${i + 1}`, name, region: get("region").slice(0, 60) || "No region", market, ...n, sponsor: yes("sponsor"), risk: yes("risk"), dated: yes("dated"), flow: parseFlow(get("flow")) });
    } catch (e) { problems.push(`Line ${i + 2}: ${(e as Error).message.replace(/\.$/, "")}.`); }
  });
  if (deals.length > 40) throw new Error("At most 40 deals at a time.");
  if (!deals.length) throw new Error(problems[0] ?? "No deals under the header line.");
  return { deals, problems };
}

/** The deals that are not in the list yet, by name and region. */
export function fresh(list: Deal[], more: Deal[]): Deal[] {
  const key = (d: Deal) => `${d.name}|${d.region}`.toLowerCase();
  const seen = new Set(list.map(key));
  return more.filter((d) => !seen.has(key(d)));
}

export interface ReplyFacts { deal: string; region: string; decision: "in" | "out" | "redraw" | "date" | "late" | "nolift"; when: string; reasons: string[]; ways: string[] }

export function replyFacts(deals: Deal[], id: string, capacity: number, a: Assumptions): ReplyFacts {
  const d = deals.find((x) => x.id === id)!;
  const s = standing(d, a);
  const p = plan(deals, capacity, a);
  const inPlan = p.chosen.includes(id);
  const when = Object.entries(p.weeks[id] ?? {}).map(([w, h]) => `${h} ${h === 1 ? "hour" : "hours"} in week ${w}`).join(", ");
  const missing = FACTS.filter(([k]) => !d[k]).map(([, n]) => n);
  const ways = wayIn(deals, id, capacity, a);
  let reasons: string[];
  if (inPlan) reasons = [`The help adds an expected ${usd(s.worth)} of yearly contract value and still lands before the decision in week ${d.decision}.`];
  else if (s.state === "redraw") reasons = [...new Set(s.stops.map((f) => `${f.title} (${f.source}).`))];
  else if (s.state === "date") reasons = [`The start is promised for week ${d.start}, but the paperwork takes ${s.lead} weeks.`];
  else if (s.state === "late") reasons = ["The decision is due this week. Help would land after it."];
  else if (s.state === "nolift") reasons = [s.facts ? "The ask does not say what our help would change." : "None of the three facts behind the ask is confirmed."];
  else if (d.hours > capacity * s.last) reasons = [`${d.hours} hours do not fit before the decision in week ${d.decision}, even with no other deal.`];
  else reasons = [`${d.hours} hours here would push out deals that add more.`];
  if (!inPlan && s.state === "open" && missing.length) reasons.push(`Not confirmed yet: ${missing.join(", ")}.`);
  const short = ways.find((w) => !w.enters);
  if (short) reasons = [...reasons.slice(0, 7), `With that changed it would add ${usd(short.worth)} a year, not yet enough to get hours.`];
  return { deal: d.name, region: d.region, decision: inPlan ? "in" : s.state === "open" ? "out" : s.state, when, reasons: reasons.slice(0, 8), ways: ways.filter((w) => w.enters).map((w) => `${w.text}.`).slice(0, 5) };
}

const API: Record<Channel, string> = { sms: "the messaging API", rcs: "the messaging API", whatsapp: "the messaging API", voice: "the voice API", email: "the email API", app: "the bank's own app", web: "the bank's payment page" };
const BY = { ai: "the AI", person: "a person", system: "a fixed message" };

/** What a regional rep needs to run the deal without the specialist. */
export function salesPlay(d: Deal, a: Assumptions): string {
  const found = checkFlow(d, a);
  const lines = [`# Sales play: ${d.name}`, "", `${d.region}. ${usd(d.value)} a year. Decision in week ${d.decision}, start promised for week ${d.start}.`, "", "## The conversation, step by step", ""];
  d.flow.forEach((s, i) => {
    lines.push(`${i + 1}. ${s.label}. ${CHANNELS[s.channel]}, ${s.direction === "out" ? "sent to" : "started by"} the customer, handled by ${BY[s.by]}. Carried by ${s.job === "login" && s.channel !== "app" ? "the identity check API" : s.job === "pay_page" ? `${API[s.channel]}, then ${API.web}` : API[s.channel]}.`);
    for (const f of found.filter((x) => x.step === s.id)) lines.push(`   - ${f.kind === "stop" ? "STOP" : `Allow ${f.weeks} weeks`}: ${f.title}. ${f.why} (${f.source})${f.fixes.length ? ` Way out: ${f.fixes.map((x) => x.label).join(", or ")}.` : ""}`);
  });
  lines.push("", "## What to bring to the bank's risk team", "");
  const ai = d.flow.some((s) => s.by === "ai");
  const ask = [
    ai && "Where a person takes over, and how the customer asks for one.",
    ai && "The sentence in which the AI says what it is.",
    d.flow.some((s) => s.direction === "out") && "The record of consent for each contact the bank starts.",
    d.flow.some((s) => s.job === "pay_page" || s.job === "card") && "Proof that no card number enters a message, a recording or a transcript.",
    d.flow.some((s) => s.job === "approve_payment" || s.job === "login") && "Which two proofs of identity are used, and what happens when the phone is lost.",
    "What is logged, for how long, and who can read it.",
  ].filter(Boolean) as string[];
  ask.forEach((x) => lines.push(`- ${x}`));
  const open = FACTS.filter(([k]) => !d[k]).map(([, n]) => n);
  lines.push("", "## Get this before you ask for hours", "", ...(open.length ? open.map((x) => `- ${x[0].toUpperCase()}${x.slice(1)}`) : ["All three facts are confirmed."]), "", "This is a planning aid, not legal advice.", "");
  return lines.join("\n");
}

export function weekPlan(deals: Deal[], capacity: number, a: Assumptions): string {
  const p = plan(deals, capacity, a);
  const cell = (x: string) => x.replace(/\|/g, "/");
  const out = [`# Specialist plan, ${capacity} hours a week`, "", `Expected contract value added: ${usd(p.worth)} a year.`, "", "| Deal | Region | Answer | Hours | Adds | Why |", "|---|---|---|---|---|---|"];
  const names = { in: "Go", out: "Rep runs the play", redraw: "Redraw first", date: "Move the start", late: "Too late to help", nolift: "No case yet" };
  for (const d of [...deals].sort((x, y) => Number(p.chosen.includes(y.id)) - Number(p.chosen.includes(x.id)))) {
    const f = replyFacts(deals, d.id, capacity, a);
    out.push(`| ${cell(d.name)} | ${cell(d.region)} | ${names[f.decision]} | ${f.when || "0"} | ${usd(standing(d, a).worth)} | ${cell([...f.reasons, ...(f.ways[0] ? [`Way in: ${f.ways[0]}`] : [])].join(" "))} |`);
  }
  return out.join("\n") + "\n";
}
