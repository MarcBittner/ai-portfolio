type State = "waiting" | "review" | "cleared" | "dead" | "confirmed" | "rejected";

interface Match {
  kind: "exact" | "likely" | "none";
  known: string | null;
  distance: number | null;
  category: string | null;
  compared: number;
  listed: number;
  phash: string;
  known_phash: string | null;
}

interface Job {
  id: string;
  partner: string;
  source: string;
  state: State;
  attempts: number;
  errors: string[];
  result: Match | null;
  reviewer: string | null;
  decision: { by: string; verdict: string; reason: string } | null;
}

interface AuditEntry {
  seq: number;
  at: number;
  actor: string;
  action: string;
  job: string;
  detail: string;
  hash: string;
}

interface Snapshot {
  jobs: Job[];
  counts: Partial<Record<State, number>>;
  duplicates: number;
  queue: string[];
  audit: AuditEntry[];
}

interface EvalRow {
  case: string;
  n: number;
  found: number;
  rate: number;
  floor: number | null;
  ok: boolean | null;
}

const session: string = sessionStorage.getItem("session") ?? crypto.randomUUID();
sessionStorage.setItem("session", session);
let snapshot: Snapshot | null = null;
let shown = "";

const el = <T extends HTMLElement = HTMLElement>(id: string): T =>
  document.getElementById(id) as T;

const esc = (s: unknown): string =>
  String(s).replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: { "x-session": session, "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : res.statusText);
  return data as T;
}

function say(text: string): void {
  el("msg").textContent = text;
}

async function update(path: string, body?: unknown, method = "POST"): Promise<void> {
  try {
    say("");
    render(await call<Snapshot>(path, method, body));
  } catch (e) {
    say(`Refused: ${(e as Error).message}`);
    render(await call<Snapshot>("/api/state"));
  }
}

function outcome(job: Job): string {
  if (job.state === "dead") return esc(job.errors[job.errors.length - 1]);
  if (job.decision) return `${esc(job.decision.by)}: ${esc(job.decision.reason)}`;
  const r = job.result;
  if (!r) return "";
  if (r.kind === "none") return "no listed file is close";
  const how = r.kind === "exact" ? "exact copy of" : `${r.distance} of 64 bits from`;
  const retried = job.errors.length ? ` (after ${job.errors.length} retries)` : "";
  return `${how} ${esc(r.known)}${retried}`;
}

function render(s: Snapshot): void {
  snapshot = s;
  const c = s.counts;
  el("summary").innerHTML = s.jobs.length
    ? `<p><b>${s.jobs.length}</b> files · <span class="review">${c.review ?? 0} waiting for review</span> · ` +
      `<span class="cleared">${c.cleared ?? 0} cleared</span> · <span class="dead">${c.dead ?? 0} dead letter</span> · ` +
      `${s.duplicates} repeat ${s.duplicates === 1 ? "delivery" : "deliveries"} ignored</p>`
    : "";
  el("jobs").innerHTML = s.jobs.length
    ? "<tr><th>File</th><th>From</th><th>What it really is</th><th>State</th><th>Tries</th><th>Outcome</th></tr>" +
      s.jobs
        .map(
          (j) =>
            `<tr><td>${j.id}</td><td>${esc(j.partner)}</td><td class="dim">${esc(j.source)}</td>` +
            `<td><span class="tag ${j.state}">${j.state === "dead" ? "dead letter" : j.state}</span></td>` +
            `<td>${j.attempts}</td><td>${outcome(j)}` +
            (j.state === "dead" ? ` <button class="alt" data-replay="${j.id}">Replay</button>` : "") +
            "</td></tr>",
        )
        .join("")
    : "";
  el("jobs")
    .querySelectorAll<HTMLButtonElement>("[data-replay]")
    .forEach((b) => (b.onclick = () => update(`/api/jobs/${b.dataset.replay}/replay`)));
  el("audit").innerHTML = s.audit.length
    ? "<tr><th>#</th><th>Who</th><th>What</th><th>File</th><th>Detail</th><th>Hash</th></tr>" +
      [...s.audit]
        .reverse()
        .map(
          (a) =>
            `<tr><td>${a.seq}</td><td>${esc(a.actor)}</td><td>${esc(a.action)}</td><td>${a.job}</td>` +
            `<td>${esc(a.detail)}</td><td><code>${a.hash.slice(0, 10)}</code></td></tr>`,
        )
        .join("")
    : "";
  const next = s.queue[0] ?? "";
  if (next !== shown) void showReview(next);
}

function draw(canvas: HTMLCanvasElement, pixels: number[][]): void {
  const ctx = canvas.getContext("2d")!;
  const image = ctx.createImageData(64, 64);
  pixels.flat().forEach((p, i) => image.data.set([p, p, p, 255], i * 4));
  ctx.putImageData(image, 0, 0);
}

function bits(hex: string, other: string): string {
  const a = BigInt(`0x${hex}`);
  const diff = a ^ BigInt(`0x${other}`);
  let cells = "";
  for (let i = 0n; i < 64n; i++) {
    cells += `<i class="${(a >> i) & 1n ? "on" : ""} ${(diff >> i) & 1n ? "diff" : ""}"></i>`;
  }
  return `<div class="bits">${cells}</div>`;
}

async function showReview(id: string): Promise<void> {
  shown = id;
  const box = el("review");
  if (!id) {
    box.innerHTML = snapshot?.jobs.length ? "The review queue is empty." : "Send the batch first.";
    return;
  }
  const data = await call<{ upload: number[][]; listed: number[][]; job: Job }>(
    `/api/jobs/${id}/pixels?session=${session}`,
  );
  if (shown !== id) return;
  const r = data.job.result!;
  box.className = "";
  box.innerHTML =
    `<p><b>${id}</b> from ${esc(data.job.partner)} · ${r.kind} match with ${esc(r.known)} (${esc(r.category)}) · ` +
    `checked ${r.compared} of ${r.listed} listed hashes</p>` +
    `<div class="pair"><figure><canvas width="64" height="64" id="c1"></canvas><figcaption>Upload</figcaption></figure>` +
    `<figure><canvas width="64" height="64" id="c2"></canvas><figcaption>Listed file</figcaption></figure>` +
    `<figure>${bits(r.phash, r.known_phash!)}<figcaption>Image hash, ${r.distance} bits differ</figcaption></figure></div>` +
    `<div class="note" id="note">Writing the reviewer note…</div>` +
    `<p>You are <select id="who"><option>reviewer-ana</option><option>reviewer-ben</option></select> ` +
    `<button id="claim">Claim it</button><span id="holder" class="dim"></span></p>` +
    `<p><input id="reason" aria-label="Reason" value="Same pattern side by side; edit does not change content."></p>` +
    `<button id="confirm">Confirm match</button><button class="alt" id="rejectbtn">Not a match</button>` +
    `<p class="dim">Try deciding before you claim, or claim as ana and then claim again as ben.</p>`;
  draw(el<HTMLCanvasElement>("c1"), data.upload);
  draw(el<HTMLCanvasElement>("c2"), data.listed);
  const who = (): string => el<HTMLSelectElement>("who").value;
  el("claim").onclick = async () => {
    await update(`/api/jobs/${id}/claim`, { reviewer: who() });
    const job = snapshot?.jobs.find((j) => j.id === id);
    if (job?.reviewer) el("holder").textContent = `held by ${job.reviewer}`;
  };
  const decide = (verdict: "confirm" | "reject") =>
    update(`/api/jobs/${id}/decide`, {
      reviewer: who(),
      verdict,
      reason: el<HTMLInputElement>("reason").value,
    });
  el("confirm").onclick = () => decide("confirm");
  el("rejectbtn").onclick = () => decide("reject");
  try {
    const note = await call<{ text: string; source: string }>(`/api/jobs/${id}/note`, "POST");
    if (shown === id) el("note").innerHTML = `${esc(note.text)}<br><span class="dim">${esc(note.source)}</span>`;
  } catch (e) {
    if (shown === id) el("note").textContent = `No note: ${(e as Error).message}`;
  }
}

async function chain(tamper: boolean): Promise<void> {
  const r = await call<{ ok: boolean; checked: number; broken_at: number | null; edited: number | null }>(
    `/api/audit/verify?tamper=${tamper}`,
  );
  el("chain").innerHTML = !r.checked
    ? "Nothing to check yet."
    : r.ok
      ? `<span class="cleared">All ${r.checked} entries intact.</span>`
      : `<span class="dead">Entry ${r.edited} was edited in a copy; the check broke at entry ${r.broken_at}.</span>`;
}

async function runEval(): Promise<void> {
  el("eval").innerHTML = "<tr><td>Running…</td></tr>";
  const r = await call<{ rows: EvalRow[]; passed: boolean }>("/api/eval");
  el("eval").innerHTML =
    "<tr><th>Test case</th><th>Matched</th><th>Rate</th><th>Gate</th></tr>" +
    r.rows
      .map((row) => {
        const unlisted = row.case.startsWith("unlisted");
        const gate =
          row.floor === null
            ? '<span class="review">known gap, not gated</span>'
            : `<span class="${row.ok ? "cleared" : "dead"}">${row.ok ? "pass" : "fail"} (${unlisted ? "at most" : "at least"} ${Math.round(row.floor * 100)}%)</span>`;
        return `<tr><td>${esc(row.case)}</td><td>${row.found} of ${row.n}</td><td>${(row.rate * 100).toFixed(1)}%</td><td>${gate}</td></tr>`;
      })
      .join("") +
    `<tr><td colspan="4"><b class="${r.passed ? "cleared" : "dead"}">Regression gate: ${r.passed ? "pass" : "fail"}</b></td></tr>`;
}

el("sample").onclick = () => update("/api/sample");
el("reset").onclick = () => {
  shown = "-";
  el("chain").innerHTML = "";
  void update("/api/reset");
};
el("verify").onclick = () => chain(false);
el("tamper").onclick = () => chain(true);
el("evalbtn").onclick = () => runEval();
void update("/api/state", undefined, "GET");
