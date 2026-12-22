import type { Edition } from "./editions";

export type Kind = "news" | "analysis" | "opinion";

export interface Article {
  slug: string;
  kind: Kind;
  section: string;
  headline: string;
  dek: string;
  author: string;
  published: string;
  body: string[];
  /** Lower rank sits higher; an edition that is absent does not carry the story. */
  rank: Partial<Record<Edition, number>>;
  home: Edition;
  video?: boolean;
}

// All stories, people and figures are invented.
export const ARTICLES: Article[] = [
  {
    slug: "coastal-cities-flood-budgets",
    kind: "news",
    section: "Climate",
    headline: "Coastal cities rewrite flood budgets after a record tide season",
    dek: "Three port authorities moved drainage spending forward by two years.",
    author: "Dana Whitfield",
    published: "2026-12-18T13:00:00Z",
    body: [
      "Port authorities in three coastal cities have moved planned drainage work forward after a season of unusually high tides.",
      "Engineers said the older pumping stations were designed for a tide line that is now crossed several times a year.",
      "Budget papers show the work will be paid for by delaying two road resurfacing programmes.",
    ],
    rank: { us: 1, emea: 3, asia: 4 },
    home: "us",
    video: true,
  },
  {
    slug: "rail-freight-night-corridor",
    kind: "news",
    section: "Economy",
    headline: "Night freight corridor opens between four European hubs",
    dek: "Operators say the timetable removes a full day from cross-border deliveries.",
    author: "Tomas Lindqvist",
    published: "2026-12-19T06:30:00Z",
    body: [
      "A shared night timetable for freight trains began this week across four hubs.",
      "Carriers said a container can now cross the corridor without waiting a day for a daytime slot.",
    ],
    rank: { emea: 1, us: 4 },
    home: "emea",
  },
  {
    slug: "chip-packaging-capacity",
    kind: "analysis",
    section: "Technology",
    headline: "The chip bottleneck has moved from fabrication to packaging",
    dek: "Capacity for assembling finished processors is now the thing to watch.",
    author: "Mei Lin Tan",
    published: "2026-12-19T02:00:00Z",
    body: [
      "For several years the shortage story was about wafers. The constraint now sits one step later, where finished dies are assembled into packages.",
      "New lines take many months to qualify, so announced capacity and usable capacity differ.",
    ],
    rank: { asia: 1, us: 2, emea: 4 },
    home: "asia",
  },
  {
    slug: "libraries-late-hours",
    kind: "opinion",
    section: "Opinion",
    headline: "Keep the libraries open late",
    dek: "Evening hours are when working people can actually use them.",
    author: "Priya Raman",
    published: "2026-12-17T15:00:00Z",
    body: [
      "A library that closes at five serves the people who least need it.",
      "Later hours cost less than most of the programmes we fund to do the same job.",
    ],
    rank: { us: 3, emea: 5 },
    home: "us",
  },
  {
    slug: "monsoon-forecast-model",
    kind: "news",
    section: "Science",
    headline: "Forecasters add soil moisture data to seasonal rain outlooks",
    dek: "The change is meant to give farmers an earlier warning of a late onset.",
    author: "Arjun Mehta",
    published: "2026-12-18T01:15:00Z",
    body: [
      "Regional forecasters will include satellite soil moisture readings in their seasonal outlook from next year.",
      "Trial runs gave slightly earlier warning of late onsets, the team said, though skill varied by region.",
    ],
    rank: { asia: 2, emea: 2 },
    home: "asia",
  },
];

export function frontPage(edition: Edition): Article[] {
  return ARTICLES.filter((a) => a.rank[edition] !== undefined).sort(
    (a, b) => a.rank[edition]! - b.rank[edition]!,
  );
}

export function findArticle(edition: Edition, slug: string): Article | undefined {
  return frontPage(edition).find((a) => a.slug === slug);
}
