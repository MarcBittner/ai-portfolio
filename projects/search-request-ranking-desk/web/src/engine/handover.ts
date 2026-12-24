import { changesWording, HORIZON_WEEKS, KINDS, num, usd } from "./forecast";
import type { Entry, Member, Plan } from "./plan";
import type { Desk, Kind } from "./types";

const DONE: Record<Kind, string[]> = {
  title: ["Title is at most 60 characters and description at most 155, both unique on the site", "The served HTML shows the new title before any script runs", "The main heading still matches the title"],
  refresh: ["The address, canonical and main heading subject are unchanged", "Each search below is answered in the first two paragraphs under its own heading", "Visible facts match the page's structured data: author, reviewer and review date on an article, price, stock and reviews in the shop"],
  merge: ["One address keeps all the content that ranks today", "Every other address answers 301 straight to it, in one hop", "Internal links and the sitemap name only the kept address", "The kept page has a canonical pointing at itself"],
  restore: ["Each address answers 200, or 301 in one hop to its closest page, never to the home page", "The canonical in the served HTML names the address we want ranked", "Only the final address is in the sitemap", "No robots rule or noindex blocks it"],
  citation: ["Each question below has a direct answer of 40 to 60 words right under its heading", "Medical reviewer, credentials and review date are visible in the served HTML", "Every health statement links to its source", "Structured data for author and reviewer validates and matches the visible text"],
  new: ["The page answers 200, has a canonical pointing at itself and is in the sitemap", "At least three related pages link to it", "No existing page targets the same main search"],
  speed: ["Field data at the 75th percentile: largest paint within 2.5 s, interaction within 200 ms, layout shift at most 0.1", "Checked on a phone profile for every page below", "Reviews, price and add to cart still work with the same structured data"],
};

function team(m: Member): string {
  const { dev, content, seo } = m.days;
  return [[dev, "development"], [content, "content"], [seo, "SEO"]].filter(([d]) => d).map(([d, t]) => `${t} ${d} d`).join(", ");
}

/** The page a developer or writer gets: what to do, how to know it is done, what is expected and when it is read. */
export function handover(e: Entry, d: Desk): string {
  return e.members.map((m) => {
    const { request: r, forecast: f, claims } = m, k = KINDS[r.kind];
    const lines = f.lines.filter((l) => l.gain > 0);
    const out = [`# ${r.title}`, `Kind: ${k.name}. Work: ${team(m)}.`, "", "Pages", ...r.pages.map((p) => `- https://${p}`)];
    if (r.wording && changesWording(r.kind)) out.push("", "Wording", `- ${r.wording}`);
    if (lines.length) out.push("", "Searches this is for", ...lines.map((l) => `- ${l.query} (${num(l.impressions)} a month${l.from ? `, now at ${l.from.toFixed(1)}` : ""}${l.aio === "none" ? "" : `, AI Overview, ${l.aio === "cited" ? "we are cited" : "we are left out"}`})`));
    out.push("", "Done when", ...DONE[r.kind].map((x) => `- [ ] ${x}`));
    if (claims?.level === "disclaimer") out.push("- [ ] The standard supplement disclaimer is on the page and the evidence is on file with the claims team");
    if (claims?.level === "review") out.push("- [ ] A medical reviewer has signed off the final text");
    if (claims?.level === "stop") out.push("- [ ] HELD: the claims team has not cleared this wording. Do not start.");
    out.push("", "Expected", r.kind === "speed"
      ? `- No extra visits. ${usd(f.value)} more orders within ${HORIZON_WEEKS} weeks`
      : `- ${num(f.visits)} more non-branded visits a month, worth ${usd(f.value)} within ${HORIZON_WEEKS} weeks`,
    `- Record used: ${Math.round(f.factor * 100)}% of the full gain, as in earlier work of this kind`,
    "", "How it is read", `- ${r.kind === "speed" ? "Orders per visit" : "Non-branded clicks"} on these pages against similar pages nobody touches, 4 full weeks from week ${k.lagWeeks} after launch`,
    `- Write down the launch date and the comparison pages before launch. Brand searches (${d.settings.brandTerms.join(", ")}) are left out`);
    return out.join("\n");
  }).join("\n\n---\n\n");
}

export function mondayNote(p: Plan, why: (e: Entry) => string): string {
  const of = (s: Entry["status"]) => p.entries.filter((e) => e.status === s);
  const part = (name: string, list: Entry[], f: (e: Entry) => string) => (list.length ? ["", name, ...list.map(f)] : []);
  return [
    `This month: ${of("now").length} items, ${num(p.visits)} more non-branded visits a month, ${usd(p.value)} within ${HORIZON_WEEKS} weeks.`,
    ...part("In, in this order", of("now"), (e) => `${e.rank}. ${e.title}: ${usd(e.value)}`),
    ...part("Waiting", of("wait"), (e) => `${e.rank}. ${e.title}: ${why(e)}`),
    ...part("Held by the claims check", of("held"), (e) => `${e.rank}. ${e.title}: ${why(e)}`),
    ...part("No case for it", of("none"), (e) => `${e.rank}. ${e.title}: ${why(e)}`),
  ].join("\n");
}
