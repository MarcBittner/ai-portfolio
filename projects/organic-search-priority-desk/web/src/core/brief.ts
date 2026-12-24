import { showDate } from "./cycle";
import type { Dates } from "./cycle";
import { num, plural, shortPage, slugWords, words } from "./text";
import { TEAM_NAME, TEAMS } from "./types";
import type { Diagnosis, Evaluated } from "./types";

export interface Brief { heading: string; blocks: { team: string; hours: number; do: string[]; accept: string[] }[]; outcome: string[] }

const url = (page: string) => (page.startsWith("/") ? page : "https://" + page);

function links(e: Evaluated, d: Diagnosis): string[] {
  const own = d.pages.find((p) => p.page === e.pages[0]);
  const about = new Set(words([slugWords(e.pages[0]), ...(own?.queries.map((q) => q.query) ?? [e.wording])].join(" ")).filter((w) => w.length > 4));
  return d.pages.filter((p) => !e.pages.includes(p.page) && !p.left && p.section === "learn" && words(slugWords(p.page)).some((w) => about.has(w)))
    .sort((a, b) => b.now - a.now).slice(0, 3).map((p) => shortPage(p.page));
}

export function forecast(e: Evaluated): string {
  const clicks = `${num(e.clicks.low)} to ${num(e.clicks.high)} more clicks in 28 days`;
  if (e.type !== "cite") return clicks;
  return `cited on ${num(e.answers.low)} to ${num(e.answers.high)} more searches in 28 days`;
}

export function writeBrief(e: Evaluated, d: Diagnosis, dates: Dates): Brief {
  if (e.members) {
    const parts = e.members.map((m) => writeBrief(m, d, dates));
    const blocks = parts[0].blocks.map((b, i) => ({
      ...b, hours: e.members!.reduce((t, m) => t + m.hours[TEAMS.find((k) => TEAM_NAME[k] === b.team)!], 0),
      do: parts.flatMap((p, j) => [`${shortPage(e.members![j].pages[0])}:`, ...(p.blocks[i]?.do ?? [])]),
    }));
    return { heading: e.title, blocks, outcome: outcome(e, dates) };
  }
  const p = d.pages.find((x) => x.page === e.pages[0]);
  const page = url(e.pages[0]);
  const top = [...(p?.queries ?? [])].sort((a, b) => (b.cur ?? b.prev!).impressions - (a.cur ?? a.prev!).impressions).slice(0, 4);
  const searches = top.map((q) => `“${q.query}”: ${num((q.cur ?? q.prev!).impressions)} searches shown, position ${(q.cur ?? q.prev!).position.toFixed(1)}`);
  const from = links(e, d);
  const linkLine = from.length ? [`Link to it from ${from.join(", ")}, with words that say what the page answers.`] : [];
  const dev: [string[], string[]] = [[], []];
  const content: [string[], string[]] = [[], []];
  const seo: [string[], string[]] = [[], []];

  switch (e.type) {
    case "restore":
      dev[0] = [`Find out why ${page} left the results. Check in this order: status code, noindex in the page or the X-Robots-Tag header, canonical, robots.txt, redirects, and the theme release before the drop.`];
      dev[1] = [`${page} answers 200 with no redirect.`, "No noindex in the HTML or the response headers.", "The canonical names this same address.", "robots.txt lets Googlebot fetch it.", "The address is in the XML sitemap and linked from the main menu or its parent page."];
      seo[0] = ["Request indexing in URL Inspection once the checks pass."];
      seo[1] = ["URL Inspection says the page is on Google."];
      break;
    case "snippet":
      seo[0] = [...searches, e.wording ? `Planned wording: “${e.wording}”.` : "Say in the title what the searcher gets, using the words of the first search.", "Keep the old title and description, so the change can be undone."];
      seo[1] = ["The title fits in about 60 characters and the description in about 155.", "Title and main heading agree, so Google has less reason to replace the title.", "The new title is in the served HTML on launch day."];
      break;
    case "refresh":
      content[0] = [...searches, "Read the pages that now stand above it and list what they answer that this one does not.", "Close those gaps. Keep the address and the parts that still rank.", ...linkLine];
      content[1] = ["Every search above has a direct answer under its own heading.", "Each health statement links to its source.", "The updated date changes only because the text changed."];
      seo[0] = ["Compare the published page with the brief on launch day."];
      seo[1] = ["The address, canonical and existing internal links are unchanged."];
      break;
    case "cite":
      content[0] = [...searches, "Open with the answer in 40 to 60 words, under a heading that asks the question.", "Name the writer and the medical reviewer, with credentials, and link each figure to a primary source.", ...linkLine];
      content[1] = ["A reader who sees only the first paragraph has the answer.", "Writer, reviewer and review date are visible on the page."];
      dev[0] = ["Mark up what the page shows: Article with author and dateModified, and reviewedBy on its WebPage."];
      dev[1] = ["The answer text and names are in the server HTML with JavaScript off.", "The markup passes the Schema.org validator and says nothing the page does not show."];
      seo[0] = ["Track the same prompts weekly. AI answers change from run to run, so one check proves nothing."];
      break;
    case "consolidate": {
      const old = url(e.pages[1]);
      content[0] = [`Move what only ${old} answers into ${page}.`, ...searches];
      content[1] = ["Nothing useful from the old page is lost."];
      dev[0] = [`Redirect ${old} to ${page}.`, "Point internal links at the page that stays."];
      dev[1] = [`${old} answers 301 and reaches ${page} in one hop.`, "The page that stays answers 200 and names itself as canonical.", "The old address is gone from the sitemap and from internal links."];
      seo[0] = ["Check both addresses in Search Console a week after launch."];
      break;
    }
    case "technical":
      dev[0] = [`Measure ${page} with field data before changing anything.`];
      dev[1] = ["For the slowest quarter of visits: LCP at most 2.5 s, INP at most 200 ms, CLS at most 0.1."];
      seo[0] = ["Record the field data on launch day and 28 days later."];
      break;
    case "new":
      content[0] = [`Working title: “${e.wording}”.`, ...(e.searches ? [`${num(e.searches)} searches in 28 days, as given in the request.`] : []), "Answer that search in the first paragraph.", ...linkLine];
      content[1] = ["No other page on the site aims at the same search.", "Writer and sources are named."];
      seo[0] = ["Agree the address before writing starts."];
  }
  const team = { dev, content, claims: [e.claims.reasons, e.claims.hours ? ["Approved in writing before launch."] : []] as [string[], string[]], seo };
  return {
    heading: e.title,
    blocks: TEAMS.filter((k) => e.hours[k] > 0).map((k) => ({ team: TEAM_NAME[k], hours: e.hours[k], do: team[k][0], accept: team[k][1] })),
    outcome: outcome(e, dates),
  };
}

function outcome(e: Evaluated, dates: Dates): string[] {
  const lines = [
    `Forecast: ${forecast(e)}.`,
    `Launch by ${showDate(dates.launch)}. Measure ${showDate(dates.from)} to ${showDate(dates.to, true)}.`,
  ];
  if (e.type === "cite") lines.push(`It worked if at least ${num(e.answers.low)} more of these searches have an AI answer that cites the page.`);
  else lines.push(`It worked if clicks end at least ${num(e.clicks.low)} above what untouched pages predict.`);
  if (e.type !== "cite" && e.readable > e.clicks.expected) lines.push(`Warning: chance alone moves this page by about ${num(e.readable)} clicks, so the result will be hard to prove.`);
  return lines;
}

export function briefText(b: Brief): string {
  return [b.heading, ...b.blocks.flatMap((x) => ["", `${x.team} (${plural(x.hours, "hour")})`, ...x.do.map((l) => "- " + l), ...(x.accept.length ? ["Done when:", ...x.accept.map((l) => "[ ] " + l)] : [])]), "", "Outcome", ...b.outcome.map((l) => "- " + l)].join("\n");
}
