export type Kind = "brand" | "agency";
export type Status = "active" | "onboarding" | "renewing" | "churned" | "lost deal";
export type CallType = "weekly" | "onboarding" | "churn" | "sales";

// name, kind, annual revenue in USD, status
export const ACCOUNTS: [string, Kind, number, Status][] = [
  ["Lumen Skincare", "brand", 7200, "renewing"],
  ["Fernway Snacks", "brand", 4800, "active"],
  ["Pebble Pet Co", "brand", 3600, "churned"],
  ["Orbit Phone Gear", "brand", 9600, "active"],
  ["Marigold Home", "brand", 4800, "onboarding"],
  ["Trailhead Apparel", "brand", 12000, "renewing"],
  ["Sunbar Nutrition", "brand", 8400, "active"],
  ["Cobalt Haircare", "brand", 6000, "churned"],
  ["Nest & Kettle", "brand", 3600, "active"],
  ["Juniper Baby", "brand", 7200, "lost deal"],
  ["Volt Fitness", "brand", 4800, "active"],
  ["Claymore Cookware", "brand", 6000, "onboarding"],
  ["Hollow Oak Candles", "brand", 2400, "active"],
  ["Brightside Dental", "brand", 4800, "active"],
  ["Kite Outdoor", "brand", 8400, "active"],
  ["Saltline Swim", "brand", 3600, "lost deal"],
  ["Northbeam Partners", "agency", 30000, "renewing"],
  ["Creator Collective", "agency", 24000, "active"],
  ["Paper Plane Agency", "agency", 18000, "churned"],
  ["Halfmoon Social", "agency", 21600, "active"],
  ["Loudhouse Affiliates", "agency", 14400, "lost deal"],
  ["Greenroom Media", "agency", 16800, "onboarding"],
];

export interface SeedProblem {
  area: "Creator discovery" | "Outreach" | "Affiliate CRM" | "Sample management" | "Analytics";
  title: string;
  workaround: string;
  rivals: "none" | "some" | "most";
  weeks: number;
  askers: number[];
  doers: number[];
  hours: number;
  quotes: [number, CallType, string][];
}

// askers and doers are 1-based account numbers from ACCOUNTS; hours is per doing account per week.
export const PROBLEMS: SeedProblem[] = [
  {
    area: "Creator discovery",
    title: "More filters in creator search",
    workaround: "Scrolling past poor matches in search results",
    rivals: "most",
    weeks: 4,
    askers: [1, 2, 4, 6, 7, 9, 11, 14, 18],
    doers: [4, 18],
    hours: 0.5,
    quotes: [
      [6, "weekly", "We need way more filters. Eye colour, pet owner, everything."],
      [1, "weekly", "Filters would be nice. Other tools have dozens."],
    ],
  },
  {
    area: "Sample management",
    title: "See which free samples turned into posted videos",
    workaround: "A spreadsheet matching shipped samples to videos by creator handle",
    rivals: "none",
    weeks: 6,
    askers: [1, 3, 16],
    doers: [1, 2, 3, 4, 6, 7, 8, 11, 15, 17, 18, 19, 20],
    hours: 3,
    quotes: [
      [3, "churn", "We sent 400 samples and could not say who posted. Finance stopped the program."],
      [1, "weekly", "My Friday is a spreadsheet of who got product and who went quiet."],
      [16, "sales", "If you can't tell me what a sample earned, I can do this in a sheet."],
    ],
  },
  {
    area: "Outreach",
    title: "Stop two campaigns messaging the same creator",
    workaround: "Exporting both lists and removing duplicates by hand",
    rivals: "some",
    weeks: 2,
    askers: [17, 20, 10, 19],
    doers: [6, 17, 18, 19, 20, 21, 22],
    hours: 2,
    quotes: [
      [19, "churn", "A creator got three pitches from us in a week and posted about it."],
      [17, "weekly", "We dedupe in a sheet before every send."],
    ],
  },
  {
    area: "Outreach",
    title: "AI writes the first message to a creator",
    workaround: "Editing a saved template before sending",
    rivals: "most",
    weeks: 3,
    askers: [2, 5, 9, 12, 13, 22],
    doers: [13],
    hours: 0.5,
    quotes: [
      [5, "onboarding", "Can it just write the messages for me?"],
      [12, "onboarding", "Everyone says their tool writes outreach now."],
    ],
  },
  {
    area: "Affiliate CRM",
    title: "One creator list across all of an agency's client brands",
    workaround: "Switching between client workspaces and copying notes",
    rivals: "none",
    weeks: 8,
    askers: [17, 19, 21, 22],
    doers: [17, 18, 19, 20, 22],
    hours: 4,
    quotes: [
      [21, "sales", "We run nine brands. Nine separate creator lists is a no."],
      [17, "weekly", "Renewal depends on seeing a creator's history across clients."],
      [19, "churn", "We built our own database because yours stops at one brand."],
    ],
  },
  {
    area: "Analytics",
    title: "Weekly client report without rebuilding it in slides",
    workaround: "Pasting exported numbers into a slide deck every Monday",
    rivals: "some",
    weeks: 3,
    askers: [17, 18, 20, 21, 6],
    doers: [17, 18, 19, 20, 21, 22],
    hours: 2.5,
    quotes: [
      [20, "weekly", "Monday morning is screenshots into slides for every client."],
      [21, "sales", "Show me the client-ready report."],
    ],
  },
  {
    area: "Sample management",
    title: "Approve sample requests by the brand's own rules",
    workaround: "Checking each request against a policy doc",
    rivals: "some",
    weeks: 4,
    askers: [4, 7, 15, 8],
    doers: [4, 7, 8, 15],
    hours: 2,
    quotes: [
      [8, "churn", "Two hundred requests a week and every one needed a click."],
      [7, "weekly", "I approve on followers and past sales. A rule could do that."],
    ],
  },
];
