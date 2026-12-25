import type { Change, Checked, Covers, Fate, Run, State, Verdict } from "./api";

export const GLYPH: Record<Fate, [glyph: string, meaning: string]> = {
  kept: ["✓", "done, kept"],
  again: ["↻", "read again"],
  new: ["+", "new"],
  do: ["!", "acts during the move"],
  skipped: ["–", "skipped"],
  asleep: ["Ⅱ", "sleeps here"],
  back: ["?", "must be asked again"],
  clash: ["×", "cannot be squared with what is done"],
  ahead: ["·", "still ahead"],
};

export const VERDICTS: Record<Verdict, { title: string; why: string }> = {
  ask: { title: "Ask again", why: "Version N would do something else than the person was shown." },
  stays: { title: "Finish on the old version", why: "Something is already done that version N would do another way." },
  moves: { title: "Move as they are", why: "Every yes and every open question still fits." },
};

export const day = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const change = (c: Change) => (c.from === null ? `${c.what}: ${c.to}` : c.to === null ? `${c.what} ${c.from} is gone` : `${c.what} ${c.from} → ${c.to}`);
export const showCard = (c: Covers) => Object.entries(c.show).map(([k, v]) => [k, String(v)] as const);

export type Phase = "checked" | "stopped" | "live";
/** What the page is about right now: a version being prepared, a move that broke off, or the runs as they are. */
export function phase(s: State): Phase {
  if (s.job && s.job.state !== "done") return "stopped";
  return s.plan && s.plan.version === s.live + 1 ? "checked" : "live";
}

export const count = (s: State, v: Verdict) => s.plan?.runs.filter((r) => r.verdict === v).length ?? 0;

/** The action that went out although the worker did not live to write it down. */
export function orphan(s: State) {
  const left = new Set(s.plan?.runs.filter((r) => r.state === "checked").map((r) => r.run));
  return s.outside.find((o) => left.has(o.run) && s.plan!.runs.some((r) => r.run === o.run && r.effects.some((e) => e.tool === o.tool)));
}

export function headline(s: State): { title: string; text: string } {
  const p = phase(s);
  const n = s.live + 1;
  if (p === "checked") {
    const all = s.plan!.runs.length;
    const parts = [
      "They wait for a person or a date.",
      `${count(s, "moves")} can move as they are.`,
      `${count(s, "ask")} must be asked again, because version ${n} would do something else than the person was shown.`,
      `${count(s, "stays")} must finish on the old version, because something is already done.`,
    ];
    return {
      title: all ? `Version ${n} is ready. ${plural(all, "agent run is", "agent runs are")} still asleep in the old one.` : `Version ${n} is ready. No run is asleep.`,
      text: all ? parts.join(" ") : "Ship it, and new events start on it.",
    };
  }
  if (p === "stopped") {
    const done = s.plan!.runs.filter((r) => r.state !== "checked").length;
    const o = orphan(s);
    return {
      title: `The worker died after ${done} of ${s.plan!.runs.length} runs.`,
      text: o
        ? `${o.tool} for run ${o.run} went out, and the worker died before it could write that down. The run itself is untouched and still on the old version. A new worker has to finish this without doing it twice.`
        : "The run it was working on is untouched and still on the old version. A new worker goes on with the rest.",
    };
  }
  const old = s.runs.filter((r) => r.version < s.live && (r.status === "waiting" || r.status === "running")).length;
  const twice = s.outside.filter((o) => o.calls > 1);
  const done = s.plan?.version === s.live ? s.plan.runs : [];
  const moved = done.filter((r) => r.state === "moved").length;
  const missed = done.filter((r) => r.state === "changed").length;
  return {
    title: `Version ${s.live} is live.${old ? ` ${plural(old, "run finishes", "runs finish")} on an old version.` : ""}`,
    text: [
      moved ? `${plural(moved, "run")} moved.` : "",
      s.job && s.job.workers > 1 && twice.length ? `It took ${s.job.workers} workers. ${twice[0].tool} for run ${twice[0].run} was sent ${twice[0].calls} times and done once, because every call carries the same key.` : "",
      missed ? `${plural(missed, "run")} stayed behind, because someone answered while the move was on.` : "",
      "Edit the definition below to prepare the next version.",
    ].filter(Boolean).join(" "),
  };
}

export type Row = { run: Run; plan: Checked | null; marks: { step: string; fate: Fate }[]; line: string; tone: Verdict | "plain" };
export type Group = { title: string; why: string; tone: Verdict | "plain"; rows: Row[] };

const waitsFor = (s: State, r: Run) => {
  const ask = r.asks.find((a) => a.state === "open");
  if (r.status === "stuck") return "Stopped with an error";
  if (r.status === "done") return "Done";
  if (r.status === "refused") return "Refused";
  if (ask) return `Wait for ${ask.covers.to}`;
  return r.until ? "Sleep until a date" : `Work in version ${s.live}`;
};

function own(s: State, r: Run): Row["marks"] {
  const steps = s.versions.find((v) => v.version === r.version)!.steps;
  return steps.map(({ id }) => {
    const e = r.journal.find((x) => x.step === id);
    return { step: id, fate: e ? (e.state === "skipped" ? "skipped" : "kept") : id === r.waiting ? (r.status === "stuck" ? "clash" : "asleep") : "ahead" };
  });
}

export function groups(s: State): Group[] {
  const checked = phase(s) !== "live";
  if (checked) {
    const list: Group[] = (["ask", "stays", "moves"] as const).map((v) => ({
      title: VERDICTS[v].title, why: VERDICTS[v].why.replace("N", String(s.plan!.version)), tone: v,
      rows: s.plan!.runs.filter((p) => p.verdict === v).flatMap((plan) => {
        const run = s.runs.find((r) => r.id === plan.run);
        return run ? [{ run, plan, marks: plan.marks, line: !plan.changes.length ? plan.reason : v === "stays" ? plan.changes.map((c) => `${c.what} ${c.from ?? "none"} is out, would be ${c.to ?? "none"}`).join(", ") : plan.changes.map(change).join(", "), tone: v }] : [];
      }),
    }));
    return list.filter((g) => g.rows.length);
  }
  const by = new Map<string, Row[]>();
  for (const r of s.runs) {
    const key = waitsFor(s, r);
    const ask = r.asks.find((a) => a.state === "open");
    const card = ask && showCard(ask.covers).at(-1);
    const again = !!ask && r.asks.some((a) => a.replaced_by === ask.id);
    const line = r.note ?? (card ? `${card[0]} ${card[1]}${again ? ", asked again" : ""}` : r.until ? `until ${day(r.until)}` : "");
    by.set(key, [...(by.get(key) ?? []), { run: r, plan: null, marks: own(s, r), line, tone: "plain" }]);
  }
  const last = ["Stopped with an error", "Refused", "Done"];
  return [...by].sort(([a], [b]) => last.indexOf(a) - last.indexOf(b)).map(([title, rows]) => ({ title, why: "", tone: "plain", rows }));
}

/** The draft to start from: after a version went live, its text with the next number. */
export const nextDraft = (s: State) => (phase(s) === "checked" ? s.draft : s.draft.replace(/^version:.*$/m, `version: ${s.live + 1}`));
