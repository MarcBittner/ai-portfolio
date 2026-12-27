import type { Cell, Reply, Tags, Ticket } from "./api";

export const TICKETS: Record<Ticket, { name: string; what: string }> = {
  canonical: { name: "One canonical per lesson and language", what: "Each copy names the main address of its own language. A page that was never translated names the original." },
  hreflang: { name: "Link the translations to each other", what: "Only main addresses carry hreflang, and only for languages the lesson is really written in." },
  sitemap: { name: "Only main addresses in the sitemap", what: "Copies and untranslated pages leave it, missing main addresses enter it." },
  index: { name: "Let crawlers in", what: "Drop noindex and the robots.txt blocks, so that crawlers can read the canonical." },
  server: { name: "Send the lesson text from the server", what: "The main address shows its text without JavaScript, which many AI crawlers do not run." },
};

export const number = (n: number) => n.toLocaleString("en-US");

const names = new Intl.DisplayNames(["en"], { type: "language" });
export function language(tag: string): string {
  try { return names.of(tag) ?? tag; } catch { return tag; }
}

export const short = (url: string) => {
  try { const u = new URL(url); return u.pathname + u.search; } catch { return url || "none"; }
};

export function headline(r: Reply): string {
  if (r.differ) return `This release would leave ${number(r.now.bad)} of ${number(r.versions)} lesson versions hard to find`;
  if (!r.now.bad && !r.now.untidy) return `Each of the ${number(r.versions)} lesson versions has one address to be found at`;
  if (!r.now.bad) return `Each lesson can be found. ${r.now.untidy} of ${number(r.versions)} versions have loose ends`;
  return `${number(r.now.bad)} of ${number(r.versions)} lesson versions are hard to find`;
}

export function toll(r: Reply): string {
  if (!r.searches) return "This crawl has no search numbers, so searches at risk cannot be counted.";
  if (!r.now.bad) return "No monthly searches are at risk.";
  return `${number(r.now.answers)} of ${number(r.searches)} monthly searches are for them. ${r.now.search === r.now.answers ? "Search engines and AI answers are hit alike."
    : r.now.search ? `At risk in search engines: ${number(r.now.search)}. At risk in AI answers: all ${number(r.now.answers)}, because many AI crawlers run no JavaScript.`
      : "Search engines can read these lessons, but many AI crawlers find no text, because they run no JavaScript."}`;
}

export function role(c: Cell): string {
  if (c.role === "main") return c.why === "it is the only address" ? "Main address: it is the only one." : `Main address for ${language(c.lang)}, because ${c.why}.`;
  if (c.role === "own") return "Same lesson, but a different text. It keeps its own address.";
  if (c.role === "untranslated") return `This page says it is in ${language(c.lang)}, but ${c.own >= 0 ? `only ${Math.round(100 * c.own)}% of its text is` : "its text is not"}. The plan treats it as a copy of ${short(c.main)}.`;
  return `A copy of ${short(c.main)}.`;
}

export const alternates = (t: Tags) => {
  const tags = Object.keys(t.hreflang ?? {}).sort();
  return tags.length ? tags.map((l) => `${l} ${short(t.hreflang![l])}`) : ["none"];
};
