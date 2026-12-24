import type { Effect, Preview, State, Totals, Verdict } from "./types";

const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const number = (n: number) => n.toLocaleString("en-US");
export const many = (n: number, one: string, more = one + "s") => `${number(n)} ${n === 1 ? one : more}`;

export function day(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${months[m - 1]} ${y}`;
}

export function plusDays(iso: string, days: number): string {
  return new Date(Date.parse(iso + "T00:00:00Z") + days * 86400000).toISOString().slice(0, 10);
}

export function headline(s: State): string {
  if (s.totals.lockedOut > 0)
    return `${many(s.librariesLockedOut, "library was", "libraries were")} turned away ${many(s.totals.lockedOut, "time")} from journals they pay for`;
  if (s.totals.leaked > 0) return "No paying library is turned away, but some readers get in without paying";
  return "Every reader of this week got what the agreements say";
}

export const effectNames: Record<string, string> = {
  newLeak: "Lets in unpaid reads", newLockout: "Shuts out a paying library", unproven: "Nobody can say who this is",
  overlap: "Overlaps another library", silentLeak: "Opens unpaid issues, nobody read them yet", silentLockout: "Shuts paid issues, nobody read them yet",
};

export const verdicts: Record<Verdict, { text: string; tone: string }> = {
  RightlyOpen: { text: "The site opens the article, and the agreement says it should.", tone: "good" },
  RightlyRefused: { text: "The site refuses, and no agreement says otherwise.", tone: "good" },
  LockedOut: { text: "The site refuses a reader whose library paid for this article.", tone: "bad" },
  Leaked: { text: "The site opens an article that nobody paid for.", tone: "warn" },
  Unproven: { text: "The site opens the article, but nobody can say who the reader is.", tone: "warn" },
};

export const rowsOfTotals: { key: keyof Totals; label: string; wrong: boolean }[] = [
  { key: "lockedOut", label: "Paid, but turned away", wrong: true },
  { key: "leaked", label: "Let in, but not paid", wrong: true },
  { key: "unproven", label: "Let in, reader unknown", wrong: true },
  { key: "rightlyOpen", label: "Rightly open", wrong: false },
  { key: "rightlyRefused", label: "Rightly refused", wrong: false },
];

export function change(before: number, after: number): string {
  const d = after - before;
  return d === 0 ? "no change" : `${d > 0 ? "+" : "−"}${number(Math.abs(d))}`;
}

export function harmLine(harms: Effect[]): string {
  const leaked = harms.filter((h) => h.kind === "newLeak").reduce((n, h) => n + h.reads, 0);
  const locked = harms.filter((h) => h.kind === "newLockout").reduce((n, h) => n + h.reads, 0);
  const parts: string[] = [];
  if (leaked) parts.push(`lets in ${many(leaked, "unpaid read")}`);
  if (locked) parts.push(`shuts out ${many(locked, "paid read")}`);
  const at = (kind: string) => new Set(harms.filter((h) => h.kind === kind).map((h) => h.who)).size;
  if (at("silentLeak")) parts.push(`opens unpaid issues that nobody read yet at ${many(at("silentLeak"), "library", "libraries")}`);
  if (at("silentLockout")) parts.push(`shuts paid issues that nobody read yet at ${many(at("silentLockout"), "library", "libraries")}`);
  if (harms.some((h) => h.kind === "overlap")) parts.push("overlaps the range of another library");
  if (harms.some((h) => h.kind === "unproven")) parts.push("lets in readers nobody can name");
  return parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
}

/** A safe change may still leave old faults in place, so the line speaks only about what the change does. */
export const verdictLine = (p: Pick<Preview, "blocked" | "harms">) => p.blocked
  ? `Stopped: this change ${harmLine(p.harms)}`
  : "Safe to publish: this change shuts out no paid read and lets in no new unpaid one";

export const publishLabel = (version: number) => `Publish as version ${version}`;
export const restoreLabel = (version: number) => `Preview going back to version ${version}`;

export const screens = ["Turned away", "Check one reader", "Versions", "Your data"] as const;
export type Screen = (typeof screens)[number];
export const hashOf = (s: Screen) => "#" + s.toLowerCase().replaceAll(" ", "-");
export const screenAt = (hash: string): Screen => screens.find((s) => hashOf(s) === hash) ?? screens[0];

export type HarmGroup = { kind: string; libraries: { who: string; reads: number; lines: { what: string; why: string }[] }[] };

/** One entry for each kind of harm and library, so that a wide change reads as a list of libraries and not of titles. */
export function groupHarms(harms: Effect[]): HarmGroup[] {
  const groups: HarmGroup[] = [];
  for (const h of harms) {
    let group = groups.find((g) => g.kind === h.kind);
    if (!group) groups.push((group = { kind: h.kind, libraries: [] }));
    let library = group.libraries.find((l) => l.who === h.who);
    if (!library) group.libraries.push((library = { who: h.who, reads: 0, lines: [] }));
    library.reads += h.reads;
    library.lines.push({ what: h.what, why: h.why });
  }
  return groups;
}
