export const AS_OF = "2026-12-01";
export const PREV_REFRESH = "2026-11-10";

export type Sector = "cybersecurity" | "healthtech" | "fintech" | "climate" | "logistics" | "devtools";
export type Stage = "pre_seed" | "seed" | "series_a" | "series_b" | "series_c";
export type SourceKind = "website" | "report" | "job";

export const SECTORS: Sector[] = ["cybersecurity", "healthtech", "fintech", "climate", "logistics", "devtools"];
export const STAGE_LABEL: Record<Stage, string> = {
  pre_seed: "Pre-seed", seed: "Seed", series_a: "Series A", series_b: "Series B", series_c: "Series C",
};
export const SECTOR_PHRASE: Record<Sector, string> = {
  cybersecurity: "a cybersecurity company",
  healthtech: "a health technology company",
  fintech: "a financial technology company",
  climate: "a climate technology company",
  logistics: "a logistics technology company",
  devtools: "a developer tools company",
};
const BLURB: Record<Sector, string[]> = {
  cybersecurity: ["We detect hostile logins and stolen credentials before an attacker moves.", "Security teams use us for threat triage and zero trust access reviews."],
  healthtech: ["We give clinic teams a single view of each patient's open orders and results.", "Care teams use us to close referral loops without phone tag."],
  fintech: ["We reconcile payments and ledgers for mid-market treasury teams.", "Finance teams use us to close the month with fewer manual credits and debits."],
  climate: ["We forecast solar output and grid congestion for project developers.", "Developers use us to plan batteries and carbon reporting."],
  logistics: ["We plan freight routes and dock appointments for regional carriers.", "Dispatch teams use us to cut empty miles and warehouse wait time."],
  devtools: ["We cut build and deploy times for platform teams.", "Developers use us to find flaky tests and slow pipelines."],
};
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const INVESTORS = ["Northbeam Ventures", "Cedar Point Capital", "Alder Row Partners", "Stonefield Capital", "Larkspur Ventures", "Meridian Oak"];

export interface Para { company: string; text: string }
export interface Source {
  id: string;
  kind: SourceKind;
  company: string | null;
  date: string;
  title: string;
  paras: Para[];
}
export interface Company {
  id: string;
  name: string;
  sector: Sector;
  hq: string | null;
  decoy: boolean;
  namesake: string | null;
  siteDate: string;
  siteNews: string | null;
  sitePrev: string;
  site: string;
}

type Via = "site" | "report" | null;
type Row = [name: string, sector: Sector, hq: string | null, stage: Stage | null, amt: number, round: string, via: Via, siteDate: string];
const ROWS: Row[] = [
  ["Halcyon Cyber", "cybersecurity", "New York, NY", "series_a", 12, "2026-06", "site", "2026-11-18"],
  ["Ironvale Security", "cybersecurity", "Boston, MA", "series_a", 9, "2026-03", "report", "2026-10-12"],
  ["Quillgate", "cybersecurity", "Austin, TX", "series_a", 15, "2026-08", "site", "2026-11-26"],
  ["Marrow Labs", "cybersecurity", null, "series_a", 11, "2026-01", "report", "2026-09-30"],
  ["Tessera Defense", "cybersecurity", "Washington, DC", "series_a", 8, "2025-11", "site", "2026-10-21"],
  ["Pylon Shield", "cybersecurity", "San Francisco, CA", "seed", 3, "2026-05", "site", "2026-11-03"],
  ["Northkey Systems", "cybersecurity", "Seattle, WA", "series_b", 40, "2026-02", "report", "2026-10-08"],
  ["Vantic Zero", "cybersecurity", "Chicago, IL", null, 0, "", null, "2026-09-22"],
  ["Carebridge Analytics", "healthtech", "Nashville, TN", "series_b", 30, "2026-04", "site", "2026-11-14"],
  ["Lumen Diagnostics", "healthtech", "Boston, MA", "series_a", 14, "2026-07", "site", "2026-11-22"],
  ["Pulsewell", "healthtech", "Denver, CO", "seed", 4, "2026-06", "report", "2026-10-02"],
  ["Medloop", "healthtech", "Austin, TX", "series_a", 10, "2026-02", "report", "2026-09-27"],
  ["Sanova Health", "healthtech", null, null, 0, "", null, "2026-10-19"],
  ["Orchid Triage", "healthtech", "Minneapolis, MN", "series_a", 7, "2025-12", "site", "2026-11-05"],
  ["Ledgerly", "fintech", "New York, NY", "seed", 5, "2026-09", "site", "2026-11-24"],
  ["Paystone Works", "fintech", "Charlotte, NC", "series_a", 18, "2026-05", "site", "2026-11-09"],
  ["Brightmint", "fintech", "San Francisco, CA", "series_b", 55, "2025-10", "report", "2026-10-15"],
  ["Tidewater Credit", "fintech", "Atlanta, GA", "seed", 3, "2026-08", "report", "2026-09-29"],
  ["Clearspan", "fintech", "Chicago, IL", null, 0, "", null, "2026-10-28"],
  ["Northwind Ledger", "fintech", "New York, NY", "series_a", 13, "2026-10", "site", "2026-11-27"],
  ["Terrawatt Systems", "climate", "Houston, TX", "series_a", 20, "2026-04", "site", "2026-11-16"],
  ["Fernhill Carbon", "climate", "Portland, OR", "seed", 4, "2026-03", "report", "2026-10-06"],
  ["Gridlark", "climate", "Oakland, CA", "series_b", 48, "2026-06", "site", "2026-11-20"],
  ["Sunmoss", "climate", "Phoenix, AZ", "series_a", 10, "2026-09", "report", "2026-10-24"],
  ["Basalt Loop", "climate", null, null, 0, "", null, "2026-09-18"],
  ["Coldframe Energy", "climate", "Denver, CO", "series_b", 35, "2025-12", "site", "2026-11-07"],
  ["Haulwise", "logistics", "Memphis, TN", "series_a", 16, "2026-06", "site", "2026-11-19"],
  ["Portcall", "logistics", "Savannah, GA", "seed", 4, "2026-02", "report", "2026-10-11"],
  ["Dockline", "logistics", "Long Beach, CA", "series_b", 44, "2026-05", "site", "2026-11-13"],
  ["Routelark", "logistics", "Columbus, OH", "series_a", 6, "2026-08", "report", "2026-10-17"],
  ["Freightpine", "logistics", null, null, 0, "", null, "2026-09-25"],
  ["Crateflow", "logistics", "Dallas, TX", "series_a", 12, "2025-11", "site", "2026-11-02"],
  ["Buildfern", "devtools", "San Francisco, CA", "seed", 5, "2026-07", "site", "2026-11-21"],
  ["Patchwright", "devtools", "New York, NY", "series_a", 17, "2026-03", "site", "2026-11-25"],
  ["Tracebird", "devtools", "Seattle, WA", "series_b", 38, "2026-01", "report", "2026-10-09"],
  ["Commitly", "devtools", null, null, 0, "", null, "2026-10-03"],
  ["Lintstack", "devtools", "Austin, TX", "series_a", 9, "2026-04", "site", "2026-11-11"],
  ["Halcyon Cyberworks", "cybersecurity", "New York, NY", "series_a", 6, "2021-10", "site", "2022-04-12"],
  ["Ledgerly Financial", "fintech", "New York, NY", "seed", 2, "2021-06", "site", "2022-02-08"],
  ["Gridlark Energy", "climate", "Oakland, CA", "series_b", 30, "2021-09", "site", "2022-03-21"],
];
const DECOY_OF: Record<string, string> = { "Halcyon Cyberworks": "Halcyon Cyber", "Ledgerly Financial": "Ledgerly", "Gridlark Energy": "Gridlark" };
const HQ_ONLY_IN_JOBS = new Set(["Pylon Shield", "Haulwise", "Dockline", "Patchwright", "Medloop"]);

const slug = (n: string) => n.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const monthYear = (ym: string) => `${MONTHS[Number(ym.slice(5, 7)) - 1]} ${ym.slice(0, 4)}`;
const money = (n: number) => `$${n}M`;

export function roundSentenceSite(name: string, stage: Stage, amt: number, ym: string, inv: string): string {
  return `In ${monthYear(ym)} ${name} closed a ${STAGE_LABEL[stage]} round of ${money(amt)} led by ${inv}.`;
}
export function roundSentenceReport(name: string, stage: Stage, amt: number, ym: string, inv: string): string {
  return `${name} announced a ${STAGE_LABEL[stage]} of ${money(amt)} in ${monthYear(ym)}, led by ${inv}.`;
}

interface Universe { companies: Company[]; sources: Source[] }

function build(): Universe {
  const companies: Company[] = [];
  const sources: Source[] = [];
  const roundOf = new Map<string, { stage: Stage; amt: number; ym: string; inv: string; via: Via }>();

  ROWS.forEach((r, i) => {
    const [name, sector, hq, stage, amt, ym, via, siteDate] = r;
    const id = `c${String(i + 1).padStart(2, "0")}`;
    const inv = INVESTORS[i % INVESTORS.length];
    const decoy = name in DECOY_OF;
    const lines = [`${name} is ${SECTOR_PHRASE[sector]}. ${BLURB[sector][i % 2]}`];
    if (hq && !HQ_ONLY_IN_JOBS.has(name)) lines.push(`Headquartered in ${hq}.`);
    if (stage && via === "site") lines.push(roundSentenceSite(name, stage, amt, ym, inv));
    if (stage) roundOf.set(name, { stage, amt, ym, inv, via });
    const prev = lines.join(" ");
    const fresh = siteDate > PREV_REFRESH;
    const siteNews = fresh && !decoy ? `New this month: ${BLURB[sector][(i + 1) % 2]}` : null;
    companies.push({
      id, name, sector, hq, decoy, namesake: decoy ? DECOY_OF[name] : null, siteDate, siteNews,
      sitePrev: prev, site: siteNews ? `${prev} ${siteNews}` : prev,
    });
    sources.push({
      id: `w-${id}`, kind: "website", company: id, date: siteDate, title: `${name} website`,
      paras: [{ company: id, text: siteNews ? `${prev} ${siteNews}` : prev }],
    });
  });

  const REPORTS: [string, string][] = [
    ["2026-02-15", "Q4 2025 portfolio note"], ["2026-03-30", "Q1 2026 portfolio note"], ["2026-05-20", "Spring 2026 market letter"],
    ["2026-07-10", "Q2 2026 portfolio note"], ["2026-08-28", "Summer 2026 market letter"], ["2026-10-05", "Q3 2026 portfolio note"],
    ["2026-11-12", "Autumn 2026 market letter"], ["2026-11-25", "November 2026 deal sheet"],
  ];
  const repParas: Para[][] = REPORTS.map(() => []);
  const firstReport = (ym: string) => REPORTS.findIndex(([d]) => d.slice(0, 7) >= ym);
  companies.forEach((c, i) => {
    const rd = roundOf.get(c.name);
    if (!rd || c.decoy) return;
    if (rd.via === "report" || (rd.via === "site" && i % 4 === 0)) {
      const k = rd.via === "report" ? firstReport(rd.ym) : REPORTS.length - 1 - (i % 2);
      if (k >= 0) repParas[k].push({ company: c.id, text: roundSentenceReport(c.name, rd.stage, rd.amt, rd.ym, rd.inv) });
    }
  });
  REPORTS.forEach(([date], k) => {
    if (repParas[k].length) return;
    const c = companies.find((x, i) => {
      const rd = roundOf.get(x.name);
      return !!rd && !x.decoy && rd.via === "site" && rd.ym <= date.slice(0, 7) && i % 2 === 1 && !repParas.some((ps) => ps.some((p) => p.company === x.id));
    });
    const rd = c && roundOf.get(c.name);
    if (c && rd) repParas[k].push({ company: c.id, text: roundSentenceReport(c.name, rd.stage, rd.amt, rd.ym, rd.inv) });
  });
  REPORTS.forEach(([date, title], k) => {
    sources.push({ id: `r-${k + 1}`, kind: "report", company: null, date, title: `Synthetic investor report: ${title}`, paras: repParas[k] });
  });

  const ROLES = ["Senior Backend Engineer", "Staff Data Engineer", "Product Designer", "Solutions Engineer", "Site Reliability Engineer", "Account Executive"];
  let j = 0;
  companies.forEach((c, i) => {
    const n = i < 20 ? 2 : 1;
    for (let k = 0; k < n; k++) {
      j++;
      const role = ROLES[(i + k * 2) % ROLES.length];
      const d = c.decoy ? `2022-0${3 + k}-1${k}` : `2026-${k === 0 ? "10" : "11"}-${String(3 + ((i * 7 + k * 5) % 24)).padStart(2, "0")}`;
      const loc = c.hq ? `Location: ${c.hq} (hybrid).` : "Location: remote.";
      sources.push({
        id: `j-${String(j).padStart(2, "0")}`, kind: "job", company: c.id, date: d, title: `${role} at ${c.name}`,
        paras: [{ company: c.id, text: `${role} at ${c.name}, ${SECTOR_PHRASE[c.sector]}. ${loc} We are hiring for this role now.` }],
      });
    }
  });
  return { companies, sources };
}

const U = build();
export const COMPANIES = U.companies;
export const SOURCES = U.sources;
export const SOURCE_BY_ID = new Map(SOURCES.map((s) => [s.id, s]));
export const COMPANY_BY_ID = new Map(COMPANIES.map((c) => [c.id, c]));
export const COMPANY_BY_SLUG = new Map(COMPANIES.map((c) => [slug(c.name), c]));
export const CITIES = [...new Set(COMPANIES.map((c) => c.hq).filter((x): x is string => !!x))].map((h) => h.split(",")[0]);
export const GUIDED_QUERIES = [
  "cybersecurity companies that have raised a series A",
  "cybersecurity companies that have raised a series A in New York",
  "fintech companies that have raised a seed round",
  "climate companies that have raised a series B",
];
export const slugOf = slug;
