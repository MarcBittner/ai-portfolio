import { compatible, norm, schoolAliases } from "./domain";

export const NICKNAMES: Record<string, string> = {
  chris: "christopher", matt: "matthew", josh: "joshua", nick: "nicholas", cam: "cameron", zach: "zachary", ben: "benjamin",
  sam: "samuel", jake: "jacob", dom: "dominic", eli: "elijah", alex: "alexander", mike: "michael", will: "william", tony: "anthony",
  jay: "jaylen", drew: "andrew", ty: "tyrese",
};
export const NICK_OF: Record<string, string> = Object.fromEntries(Object.entries(NICKNAMES).map(([n, f]) => [f, n]));

export interface Listing {
  first: string;
  last: string;
  sport: string;
  position?: string | null;
  class?: string | null;
  home_town?: string | null;
  height?: number | null;
  previous_school?: string | null;
}
export interface Candidate extends Listing {
  athlete_id: string;
  origin_school: string;
}
export interface Scored {
  athlete_id: string;
  score: number;
  reasons: string[];
  blocked: string | null;
}
export interface Resolution {
  decision: "merge" | "review" | "none";
  athlete_id: string | null;
  ranked: Scored[];
}

function edit1(a: string, b: string): boolean {
  if (a === b) return true;
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  if (a.length === b.length) return a.slice(i + 1) === b.slice(i + 1);
  return a.length > b.length ? a.slice(i + 1) === b.slice(i) : a.slice(i) === b.slice(i + 1);
}

function firstMatch(a: string, b: string): "exact" | "nick" | "initial" | "none" {
  const x = norm(a), y = norm(b);
  if (x === y) return "exact";
  const fx = NICKNAMES[x] ?? x, fy = NICKNAMES[y] ?? y;
  if (fx === fy) return "nick";
  if ((x.length <= 2 && y.startsWith(x[0])) || (y.length <= 2 && x.startsWith(y[0]))) return "initial";
  return "none";
}

const classOk = (a?: string | null, b?: string | null) => {
  if (!a || !b) return true;
  const o = ["FR", "SO", "JR", "SR", "GR"];
  const d = o.indexOf(b) - o.indexOf(a);
  return d === 0 || d === 1;
};

// A near miss is shown as one: it raises the score, and it is not agreement.
export const isClose = (reason: string) => reason.includes("(") || reason === "first initial only";

export function sameSchool(a: string | null | undefined, b: string | null | undefined): boolean {
  if (!a || !b) return false;
  const x = norm(a);
  return schoolAliases(b).some((al) => norm(al) === x) || schoolAliases(a).some((al) => norm(al) === norm(b));
}

export function score(rec: Listing, c: Candidate): Scored {
  const reasons: string[] = [];
  let s = 0;
  let blocked: string | null = null;
  const block = (why: string) => {
    if (!blocked) blocked = why;
  };
  if (rec.sport !== c.sport) block("different sport");
  if (norm(rec.last) === norm(c.last)) {
    s += 0.25;
    reasons.push("last name");
  } else if (edit1(norm(rec.last), norm(c.last))) {
    s += 0.15;
    reasons.push("last name (one letter off)");
  } else block("different last name");
  const fm = firstMatch(rec.first, c.first);
  if (fm === "exact") {
    s += 0.2;
    reasons.push("first name");
  } else if (fm === "nick") {
    s += 0.17;
    reasons.push("first name (nickname)");
  } else if (fm === "initial") {
    s += 0.05;
    reasons.push("first initial only");
  } else block("different first name");
  if (rec.position && c.position) {
    if (rec.position === c.position) {
      s += 0.1;
      reasons.push("position");
    } else if (compatible(rec.position, c.position)) {
      s += 0.05;
      reasons.push("position (compatible)");
    }
  }
  if (!classOk(c.class, rec.class)) block("class does not fit");
  else if (rec.class && c.class) {
    s += 0.05;
    reasons.push(rec.class === c.class ? "class" : "class (one year on)");
  }
  if (rec.height && c.height) {
    const d = Math.abs(rec.height - c.height);
    if (d <= 1) {
      s += 0.1;
      reasons.push(d ? "height (1 in off)" : "height");
    } else if (d <= 2) {
      s += 0.04;
      reasons.push("height (2 in off)");
    } else if (d > 3) block("height differs by more than 3 in");
  }
  if (rec.previous_school) {
    if (sameSchool(rec.previous_school, c.origin_school)) {
      s += 0.2;
      reasons.push("previous school");
    } else block("previous school differs");
  }
  if (rec.home_town && c.home_town) {
    if (norm(rec.home_town) === norm(c.home_town)) {
      s += 0.1;
      reasons.push("home town");
    } else block("home town differs");
  }
  return { athlete_id: c.athlete_id, score: Math.round(s * 100) / 100, reasons, blocked };
}

export function resolve(rec: Listing, cands: Candidate[]): Resolution {
  const scored = cands.map((c) => score(rec, c));
  const ok = scored.filter((x) => !x.blocked).sort((a, b) => b.score - a.score);
  if (!ok.length || ok[0].score < 0.4) return { decision: "none", athlete_id: null, ranked: ok.slice(0, 3) };
  const [top, second] = ok;
  const c = cands.find((x) => x.athlete_id === top.athlete_id)!;
  const strongFirst = firstMatch(rec.first, c.first) !== "initial";
  const prevOk = !!rec.previous_school && sameSchool(rec.previous_school, c.origin_school);
  const clear = top.score >= 0.8 && strongFirst && prevOk && (!second || top.score - second.score >= 0.25);
  return { decision: clear ? "merge" : "review", athlete_id: clear ? top.athlete_id : null, ranked: ok.slice(0, 3) };
}
