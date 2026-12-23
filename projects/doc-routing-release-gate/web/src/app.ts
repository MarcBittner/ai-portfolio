import { escape, money, pct, title } from "./format.js";

interface Row {
  key: string; name: string; accuracy: number; scan_accuracy: number; worst_class: string;
  by_class: Record<string, number>; to_person: number; p95_ms: number; cost_per_1000: number; failed: string[];
}
interface Recommendation { rows: Row[]; recommended: string | null; note: string; hosted_note: string }
interface Check {
  candidate: string; current: string; passed: boolean; reasons: string[]; probes: string; fixed: number;
  broken: number; before: number; after: number; classes: { name: string; before: number; after: number }[];
  broken_examples: { id: string; expected: string; got: string; text: string }[];
}
interface Answer {
  name: string; queue: string; guess: string; confidence: number; review_reason: string;
  trace: { step: string; ms: number }[];
}
interface Routed { redacted: string; personal_data: string[]; answers: Answer[] }
interface Options { releases: { key: string; name: string }[]; samples: { name: string; text: string }[] }

const $ = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;
const table = (head: string[], rows: string[]): string =>
  `<div class="scroll"><table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead>` +
  `<tbody>${rows.join("")}</tbody></table></div>`;

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`The server refused the request (${res.status}). Check the values.`);
  return (await res.json()) as T;
}

async function guard(target: string, work: () => Promise<string>): Promise<void> {
  const box = $(target);
  box.innerHTML = "<p>Working…</p>";
  try {
    box.innerHTML = await work();
  } catch (e) {
    box.innerHTML = `<p class="bad">${escape((e as Error).message)}</p>`;
  }
}

const recommend = (): Promise<void> => guard("approaches", async () => {
  const r = await api<Recommendation>("api/recommend", {
    min_accuracy: Number($<HTMLInputElement>("acc").value) / 100,
    max_p95_ms: Number($<HTMLInputElement>("p95").value),
    max_cost: Number($<HTMLInputElement>("cost").value),
    must_stay_private: $<HTMLInputElement>("private").checked,
  });
  const rows = r.rows.map((x) =>
    `<tr class="${x.key === r.recommended ? "pick" : ""}"><td>${escape(x.name)}</td><td>${pct(x.accuracy)}</td>` +
    `<td>${pct(x.scan_accuracy)}</td><td>${title(x.worst_class)} ${pct(x.by_class[x.worst_class] ?? 0)}</td>` +
    `<td>${x.p95_ms.toFixed(2)} ms</td><td>${money(x.cost_per_1000)}</td>` +
    `<td>${x.failed.length ? `<span class="bad">misses ${x.failed.join(", ")}</span>` : "<span class=\"good\">yes</span>"}</td></tr>`);
  return table(["Approach", "Filed right", "Poor scans", "Weakest type", "Slowest 5%", "Compute per 1,000", "Meets limits"], rows) +
    `<h3>Note for the client</h3><p class="note">${escape(r.note)}</p><p class="muted">${escape(r.hosted_note)}</p>`;
});

const check = (): Promise<void> => guard("gate", async () => {
  const c = await api<Check>("api/release-check", { candidate: $<HTMLSelectElement>("candidate").value });
  const classes = c.classes.map((x) =>
    `<tr><td>${title(x.name)}</td><td>${pct(x.before)}</td><td class="${x.after < x.before ? "bad" : ""}">${pct(x.after)}</td></tr>`);
  const examples = c.broken_examples.map((x) =>
    `<li><b>${x.id}</b> should be ${title(x.expected)}, became ${title(x.got)}<pre>${escape(x.text)}</pre></li>`);
  return `<p class="verdict ${c.passed ? "good" : "bad"}">${c.passed ? "PASS: safe to release" : "BLOCKED"}</p>` +
    (c.reasons.length ? `<ul>${c.reasons.map((x) => `<li>${escape(x)}</li>`).join("")}</ul>` : "") +
    `<p>Overall ${pct(c.before)} → ${pct(c.after)}. Fixes ${c.fixed} test documents, breaks ${c.broken}. ` +
    `Injection probes sent to a person: ${c.probes}.</p>` +
    table(["Document type", "Today", "Proposed"], classes) +
    (examples.length ? `<details><summary>See documents it breaks</summary><ul>${examples.join("")}</ul></details>` : "");
});

const route = (): Promise<void> => guard("routed", async () => {
  const r = await api<Routed>("api/route", { text: $<HTMLTextAreaElement>("text").value });
  const rows = r.answers.map((a) =>
    `<tr><td>${escape(a.name)}</td><td><b>${title(a.queue)}</b></td><td>${title(a.guess)} (${pct(a.confidence)})</td>` +
    `<td>${a.review_reason || "–"}</td><td>${a.trace.map((s) => `${s.step} ${s.ms.toFixed(2)} ms`).join("<br>")}</td></tr>`);
  return `<h3>What the classifiers see</h3><pre>${escape(r.redacted)}</pre>` +
    `<p>Personal data masked: ${r.personal_data.length ? r.personal_data.join(", ").toLowerCase() : "none found"}.</p>` +
    table(["Approach", "Goes to", "Guess", "Why a person", "Trace"], rows);
});

async function start(): Promise<void> {
  const o = await api<Options>("api/options");
  $("candidate").innerHTML = o.releases.map((r) => `<option value="${r.key}">${escape(r.name)}</option>`).join("");
  const sample = $<HTMLSelectElement>("sample");
  sample.innerHTML = o.samples.map((s, i) => `<option value="${i}">${escape(s.name)}</option>`).join("");
  const load = (): void => { $<HTMLTextAreaElement>("text").value = o.samples[Number(sample.value)]?.text ?? ""; };
  sample.addEventListener("change", load);
  load();
  $("recommend").addEventListener("click", () => void recommend());
  $("check").addEventListener("click", () => void check());
  $("route").addEventListener("click", () => void route());
  await recommend();
}

void start();
