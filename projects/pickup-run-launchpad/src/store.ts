import { type CrewImport, formatHour } from "./chat.js";

export type Step = "signup" | "onboarded" | "import_started" | "crew_imported" | "game_drafted" | "game_hosted" | "invites_sent" | "rsvp";
export const STEPS: Step[] = ["signup", "onboarded", "import_started", "crew_imported", "game_drafted", "game_hosted", "invites_sent", "rsvp"];

export interface Game {
  id: string;
  title: string;
  court: string;
  day: string;
  hour: number;
  host: string;
  crew: string[];
  rsvps: { name: string; status: "in" | "out"; showed?: boolean }[];
  recap?: Recap;
}

export interface Recap {
  headline: string;
  turnout: number;
  noShows: string[];
  nextRun: string;
}

export interface Reminder {
  to: string;
  when: string;
  text: string;
}

interface Ev {
  user: string;
  step: Step;
}

export class Store {
  games = new Map<string, Game>();
  events: Ev[] = [];
  private seq = 0;

  track(user: string, step: Step): void {
    this.events.push({ user, step });
  }

  funnel(): { step: Step; users: number; pct: number }[] {
    const sets = STEPS.map((s) => new Set(this.events.filter((e) => e.step === s).map((e) => e.user)));
    const top = Math.max(1, sets[0]!.size);
    return STEPS.map((step, i) => ({ step, users: sets[i]!.size, pct: Math.round((sets[i]!.size / top) * 100) }));
  }

  host(user: string, imp: CrewImport | null, input: { title?: string; court?: string; day?: string; hour?: number }): Game {
    const title = (input.title ?? imp?.suggestedName ?? "Pickup Run").slice(0, 60);
    const court = (input.court ?? imp?.court ?? "TBD court").slice(0, 60);
    const day = input.day ?? imp?.slot?.day ?? "Saturday";
    const hour = Number.isInteger(input.hour) ? (input.hour as number) : imp?.slot?.hour ?? 9;
    const id = `${slug(title)}-${(++this.seq).toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`;
    const crew = imp ? imp.members.map((m) => m.name) : [];
    const game: Game = { id, title, court, day, hour, host: user, crew, rsvps: [] };
    this.games.set(id, game);
    this.track(user, "game_drafted");
    this.track(user, "game_hosted");
    return game;
  }

  rsvp(id: string, name: string, status: "in" | "out"): Game | undefined {
    const g = this.games.get(id);
    if (!g) return undefined;
    const existing = g.rsvps.find((r) => r.name === name);
    if (existing) existing.status = status;
    else g.rsvps.push({ name: name.slice(0, 40), status });
    if (status === "in") this.track(g.host, "rsvp");
    return g;
  }

  finish(id: string, showed: string[]): Game | undefined {
    const g = this.games.get(id);
    if (!g) return undefined;
    for (const r of g.rsvps) r.showed = showed.includes(r.name);
    g.recap = recap(g);
    return g;
  }
}

export function slug(s: string): string {
  return s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 30) || "run";
}

export function reminders(g: Game): Reminder[] {
  const when = `${g.day} ${formatHour(g.hour)}`;
  const out: Reminder[] = [
    { to: "everyone invited", when: "right after hosting", text: `${g.title}: ${when} at ${g.court}. Tap to say you're in.` },
    { to: "crew who have not answered", when: "24h before", text: `Run tomorrow at ${g.court}. We need ${Math.max(0, 10 - g.rsvps.filter((r) => r.status === "in").length)} more for 5v5.` },
    { to: "players who are in", when: "2h before", text: `Leave soon: ${g.court} at ${formatHour(g.hour)}.` },
  ];
  const ins = g.rsvps.filter((r) => r.status === "in").length;
  if (ins >= 10) out.splice(1, 1);
  return out;
}

export function recap(g: Game): Recap {
  const ins = g.rsvps.filter((r) => r.status === "in");
  const turnout = ins.filter((r) => r.showed).length;
  const noShows = ins.filter((r) => !r.showed).map((r) => r.name);
  const full = turnout >= 10;
  return {
    headline: full ? `Full court: ${turnout} hoopers ran ${g.title}` : `${turnout} showed for ${g.title}${turnout >= 6 ? ", enough for 3v3" : ", short a run"}`,
    turnout,
    noShows,
    nextRun: `Same time next ${g.day}? ${noShows.length ? `${noShows.length} no-show${noShows.length > 1 ? "s" : ""} get a nudge.` : "Everyone showed."}`,
  };
}

export function esc(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

export function eventPage(g: Game, origin: string): string {
  const url = `${origin}/e/${g.id}`;
  const when = `${g.day} ${formatHour(g.hour)}`;
  const ins = g.rsvps.filter((r) => r.status === "in");
  const body = g.recap
    ? `<h2>Recap</h2><p>${esc(g.recap.headline)}</p><p>${esc(g.recap.nextRun)}</p>`
    : `<p>${ins.length} in so far${ins.length ? ": " + esc(ins.map((r) => r.name).join(", ")) : ""}</p>
<form method="post" action="/e/${esc(g.id)}/rsvp"><input name="name" placeholder="Your name" required maxlength="40"><button name="status" value="in">I'm in</button><button name="status" value="out">Out</button></form>`;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(g.title)}</title>
<meta property="og:title" content="${esc(g.title)}"><meta property="og:description" content="${esc(when)} at ${esc(g.court)}. ${ins.length} in.">
<meta property="og:url" content="${esc(url)}"><meta name="app-deep-link" content="pickuprun://e/${esc(g.id)}">
<link rel="stylesheet" href="/style.css"></head><body><main class="card"><h1>${esc(g.title)}</h1><p class="big">${esc(when)} · ${esc(g.court)}</p>${body}
<p class="small">Open in the app: <a href="pickuprun://e/${esc(g.id)}">pickuprun://e/${esc(g.id)}</a></p></main></body></html>`;
}
