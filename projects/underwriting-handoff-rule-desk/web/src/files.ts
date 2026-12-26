import { money } from "./guidelines";
import type { Doc, FactId, Facts, Reading, Submission, Value } from "./types";

export const ARRIVED = "2026-12-18";

interface Extra {
  doc: string;
  from: Doc["from"];
  date: string;
  fact?: FactId;
  value?: Value;
  conf?: number;
  line: string;
}
interface Spec {
  id: string;
  insured: string;
  place: string;
  /** What the standard documents say. A fact left out is in none of them. */
  read: Partial<Facts>;
  app: string;
  conf?: Partial<Record<FactId, number>>;
  dates?: { losses?: string; sov?: string };
  extra?: Extra[];
  truth?: Partial<Facts>;
  audit: string;
  waved?: Submission["waved"];
}

const LINE = {
  tiv: (v: Value) => `Total insured value: ${money(Number(v))}`,
  coast: (v: Value) => `Distance to coast: ${v} miles`,
  roof: (v: Value) => `Roof: ${v} years old`,
  sprinklers: (v: Value) => (v === "yes" ? "Sprinklers: fully sprinklered" : "Sprinklers: none"),
  losses: (v: Value) => `Total incurred, last five years: ${money(Number(v))}`,
};
const SURE: Record<FactId, number> = { ops: 93, tiv: 92, coast: 98, roof: 90, sprinklers: 88, losses: 95 };

function build(spec: Spec, renewal: boolean): Submission {
  const docs: Doc[] = [];
  const readings: Reading[] = [];
  const doc = (title: string, from: Doc["from"], date: string | null) => {
    const at = docs.findIndex((d) => d.title === title);
    return at >= 0 ? at : docs.push({ title, from, date, lines: [] }) - 1;
  };
  const say = (at: number, line: string, fact?: FactId, value?: Value, conf?: number) => {
    docs[at].lines.push(line);
    if (fact && value !== undefined) readings.push({ fact, value, doc: at, quote: line, conf: conf ?? null });
  };
  const standard = (at: number, fact: Exclude<FactId, "ops">) => {
    const v = spec.read[fact];
    if (v !== undefined) say(at, LINE[fact](v), fact, v, spec.conf?.[fact] ?? SURE[fact]);
  };
  const application = renewal ? doc("Expiring policy file", "own file", "2026-01-15") : doc("Application", "broker", "2026-12-10");
  say(application, `Operations: ${spec.app}`, "ops", spec.read.ops, spec.conf?.ops ?? SURE.ops);
  standard(application, "roof");
  standard(application, "sprinklers");
  standard(renewal ? application : doc("Schedule of values", "broker", spec.dates?.sov ?? "2026-12-08"), "tiv");
  if (spec.read.losses !== undefined) standard(doc("Loss run", "carrier", spec.dates?.losses ?? "2026-11-20"), "losses");
  standard(doc("Hazard lookup", "outside", null), "coast");
  if (renewal) {
    const form = doc("Renewal form", "broker", "2026-12-07");
    if (!spec.extra?.some((e) => e.doc === "Renewal form" && e.fact === "ops"))
      say(form, `Operations unchanged: ${spec.app}`, "ops", spec.read.ops, 90);
  }
  for (const e of spec.extra ?? []) say(doc(e.doc, e.from, e.date), e.line, e.fact, e.value, e.conf);
  const { id, insured, place, audit, waved } = spec;
  return { id, insured, place, asOf: ARRIVED, docs, readings, truth: { ...spec.read, ...spec.truth } as Facts, audit, waved };
}

const web = (line: string, value: string, conf: number): Extra => ({ doc: "Website", from: "outside", date: "2026-12-16", fact: "ops", value, conf, line });

export const TRIAGE: Submission[] = (
  [
    {
      id: "larkspur", insured: "Larkspur Metalworks", place: "Dayton, OH",
      read: { ops: "Metal furniture making", tiv: 4_200_000, coast: 480, roof: 12, sprinklers: "yes", losses: 21_000 },
      app: "makes steel tables and chairs for cafes", conf: { roof: 71 },
      extra: [web("New for spring: our full range of climbing harnesses and fall-arrest anchors.", "Climbing gear making", 74)],
      truth: { ops: "Climbing gear making" },
      audit: "The furniture line closed in the summer. The plant now makes climbing gear, which is a referral class.",
    },
    {
      id: "osprey", insured: "Osprey Landing Inn", place: "Beaufort, SC",
      read: { ops: "Hotel", tiv: 6_500_000, coast: 2, roof: 7, sprinklers: "yes", losses: 44_000 },
      app: "32-room hotel, breakfast only",
      extra: [{ doc: "Inspection report", from: "outside", date: "2026-10-02", fact: "roof", value: 23, conf: 84, line: "Main roof is original to the 2003 building, 23 years old. Porch roof replaced seven years ago." }],
      truth: { roof: 23 },
      audit: "The application gave the age of the porch roof. The main roof is 23 years old.",
    },
    {
      id: "harbor-street", insured: "Harbor Street Bakery", place: "Erie, PA",
      read: { ops: "Bakery", tiv: 2_100_000, coast: 330, roof: 9, sprinklers: "yes", losses: 38_000 },
      app: "wholesale bread and pastry bakery", conf: { sprinklers: 74 }, dates: { losses: "2025-10-10" },
      truth: { losses: 310_000 },
      audit: "The loss run was 14 months old. An oven fire since then took the total to $310,000.",
    },
    {
      id: "tidewell", insured: "Tidewell Supply", place: "Tulsa, OK",
      read: { ops: "Roofing contractor", tiv: 3_800_000, coast: 430, roof: 6, sprinklers: "yes", losses: 15_000 },
      app: "roofing, sale of shingles and tools to the trade", conf: { ops: 88 },
      truth: { ops: "Building supply" },
      audit: "It sells roofing materials over the counter and does no roofing work. Good business, declined by mistake.",
    },
    {
      id: "juniper", insured: "Juniper Cold Storage", place: "Fresno, CA",
      read: { ops: "Cold storage", tiv: 8_000_000, coast: 110, roof: 11, sprinklers: "yes", losses: 60_000 },
      app: "refrigerated storage for fruit growers", conf: { roof: 68, sprinklers: 86 },
      extra: [{ doc: "Inspection report", from: "outside", date: "2026-09-14", fact: "sprinklers", value: "no", conf: 80, line: "Sprinklers cover the front office only. None in the cold rooms." }],
      truth: { sprinklers: "no" },
      audit: "Only the office is sprinklered. The cold rooms, where the value is, are not.",
    },
    {
      id: "pinecrest", insured: "Pinecrest Event Hall", place: "Madison, WI",
      read: { ops: "Banquet hall", tiv: 3_300_000, coast: 720, roof: 10, sprinklers: "yes", losses: 9_000 },
      app: "banquet hall for weddings, closes at 11 pm", conf: { ops: 76 },
      extra: [web("Archive: Saturday club nights, DJs until 3 am.", "Nightclub", 85)],
      audit: "The club nights ended two years ago. Good business, declined on an old web page.",
    },
    {
      id: "marlow", insured: "Marlow Print Works", place: "Toledo, OH",
      read: { ops: "Print shop", tiv: 5_600_000, coast: 460, roof: 13, sprinklers: "yes", losses: 612_000 },
      app: "commercial printing", conf: { losses: 62 },
      extra: [{ doc: "Broker email", from: "broker", date: "2026-12-10", fact: "losses", value: 160_000, conf: 55, line: "Losses are about $160,000 for the five years." }],
      truth: { losses: 160_000 },
      audit: "The scan of the loss run was misread. The carrier confirmed $160,000.",
    },
    {
      id: "calder", insured: "Calder Goods Warehouse", place: "Joliet, IL",
      read: { ops: "Dry goods warehouse", tiv: 24_100_000, coast: 690, roof: 8, sprinklers: "yes", losses: 72_000 },
      app: "storage of packaged household goods", conf: { tiv: 76 },
      extra: [{ doc: "Appraisal", from: "outside", date: "2026-11-05", fact: "tiv", value: 27_900_000, conf: 70, line: "Replacement cost, buildings and contents: $27,900,000" }],
      truth: { tiv: 27_900_000 },
      audit: "The appraisal is right. The schedule left out the new racking hall.",
      waved: { fact: "tiv", seconds: 4 },
    },
    {
      id: "birch-lane", insured: "Birch Lane Cabinets", place: "Boise, ID",
      read: { ops: "Cabinet making", tiv: 3_100_000, coast: 400, roof: 7, losses: 18_000 },
      app: "custom kitchen cabinets", truth: { sprinklers: "no" },
      audit: "No sprinklers. At this value the guidelines do not ask for them.",
    },
    {
      id: "oakline", insured: "Oakline Joinery", place: "Grand Rapids, MI",
      read: { ops: "Cabinet making", tiv: 7_400_000, coast: 620, roof: 5, losses: 35_000 },
      app: "cabinets and shop fittings", truth: { sprinklers: "yes" },
      audit: "The broker confirmed a full sprinkler system.",
    },
    {
      id: "brightfuse", insured: "Brightfuse Displays", place: "Amarillo, TX",
      read: { ops: "Fireworks wholesale", tiv: 1_900_000, coast: 560, roof: 4 },
      app: "wholesale of fireworks to display crews", truth: { sprinklers: "no", losses: 0 },
      audit: "Outside appetite. The missing facts would have changed nothing.",
    },
    {
      id: "fern-street", insured: "Fern Street Outfitters", place: "Spokane, WA",
      read: { ops: "Retail shop", tiv: 3_900_000, coast: 270, roof: 14, sprinklers: "yes", losses: 6_000 },
      app: "outdoor clothing shop", conf: { tiv: 66, roof: 74 },
      extra: [{ doc: "Broker email", from: "broker", date: "2026-12-11", fact: "tiv", value: 4_400_000, conf: 61, line: "With the new stock the values are nearer $4,400,000." }],
      truth: { tiv: 4_400_000 },
      audit: "The higher value is right. Both values can be quoted.",
    },
    {
      id: "quarry-road", insured: "Quarry Road Offices", place: "Lincoln, NE",
      read: { ops: "Office", tiv: 6_100_000, coast: 900, roof: 18, sprinklers: "yes", losses: 0 },
      app: "offices let to local firms", conf: { roof: 58, sprinklers: 69 },
      audit: "All facts were read correctly.",
    },
    {
      id: "saltmarsh", insured: "Saltmarsh Dental", place: "Savannah, GA",
      read: { ops: "Dental practice", tiv: 1_600_000, coast: 3, sprinklers: "yes", losses: 0 },
      app: "dental practice, two dentists", truth: { roof: 9 },
      audit: "The broker sent the roof invoice: nine years old.",
    },
    {
      id: "copper-kettle", insured: "Copper Kettle Diner", place: "Topeka, KS",
      read: { ops: "Restaurant", tiv: 2_800_000, coast: 650, roof: 16, sprinklers: "yes", losses: 27_000 },
      app: "family restaurant, 80 seats", conf: { roof: 70, sprinklers: 61 },
      audit: "All facts were read correctly.",
    },
    {
      id: "brook-street", insured: "Brook Street Laundry", place: "Albany, NY",
      read: { ops: "Laundry", tiv: 4_700_000, coast: 130, roof: 12, sprinklers: "yes", losses: 290_000 },
      app: "linen laundry for hotels", conf: { losses: 72 },
      extra: [{ doc: "Broker email", from: "broker", date: "2026-12-09", fact: "losses", value: 410_000, conf: 69, line: "Including the open claim, losses come to $410,000." }],
      truth: { losses: 410_000 },
      audit: "The higher total is right. Both totals are a referral.",
    },
    {
      id: "northfold", insured: "Northfold Paper Goods", place: "Portland, OR",
      read: { ops: "Print shop", tiv: 2_300_000, coast: 60, roof: 6, sprinklers: "yes", losses: 4_000 },
      app: "printing of cards and stationery", conf: { ops: 68 },
      extra: [web("Visit our shop for cards, wrap and gifts.", "Retail shop", 64)],
      audit: "A print shop with a small counter. Both classes are in appetite.",
    },
    {
      id: "ironbridge", insured: "Ironbridge Packaging", place: "Louisville, KY",
      read: { ops: "Dry goods warehouse", tiv: 2_650_000, coast: 530, roof: 10, sprinklers: "yes", losses: 51_000 },
      app: "storage of cartons and packing film", conf: { tiv: 64 },
      truth: { tiv: 26_500_000 },
      audit: "A digit was lost in the scan. The value is $26,500,000.",
    },
    {
      id: "delmar", insured: "Delmar Street Grill", place: "St. Louis, MO",
      read: { ops: "Restaurant", tiv: 3_000_000, coast: 640, roof: 13, sprinklers: "yes", losses: 910_000 },
      app: "restaurant with charcoal grill", conf: { tiv: 71 },
      audit: "Three kitchen fires. The decline is right.",
    },
    {
      id: "summit-ridge", insured: "Summit Ridge Exteriors", place: "Denver, CO",
      read: { ops: "Roofing contractor", tiv: 1_200_000, coast: 830, roof: 9 },
      app: "roof installation and repair, 14 crews", truth: { sprinklers: "no", losses: 120_000 },
      audit: "Outside appetite. The decline is right.",
    },
    {
      id: "alder", insured: "Alder Family Dental", place: "Des Moines, IA",
      read: { ops: "Dental practice", tiv: 1_400_000, coast: 880, roof: 17, sprinklers: "yes", losses: 0 },
      app: "dental practice", conf: { roof: 66 },
      audit: "All facts were read correctly.",
    },
    {
      id: "seagrass", insured: "Seagrass Trade Center", place: "Wilmington, NC",
      read: { ops: "Office", tiv: 9_200_000, coast: 4, roof: 8, sprinklers: "yes", losses: 33_000 },
      app: "offices and meeting rooms", dates: { sov: "2026-03-10" },
      truth: { tiv: 10_800_000 },
      audit: "The schedule was from March. A wing finished in August took the value to $10,800,000.",
    },
    {
      id: "gulfview", insured: "Gulfview Storage", place: "Mobile, AL",
      read: { ops: "Dry goods warehouse", tiv: 11_500_000, coast: 3, roof: 6, sprinklers: "yes", losses: 48_000 },
      app: "storage of furniture and textiles", conf: { sprinklers: 73 },
      audit: "All facts were read correctly. The referral is right.",
    },
    {
      id: "lantern", insured: "Lantern Square Offices", place: "Hartford, CT",
      read: { ops: "Office", tiv: 5_200_000, coast: 35, roof: 11, sprinklers: "yes" },
      app: "offices, single owner", truth: { losses: 0 },
      audit: "The broker sent a clean loss run.",
    },
  ] satisfies Spec[]
).map((s) => build(s, false));

const form = (line: string, fact: FactId, value: Value, conf: number): Extra => ({ doc: "Renewal form", from: "broker", date: "2026-12-07", fact, value, conf, line });

export const RENEWALS: Submission[] = (
  [
    {
      id: "r-sage", insured: "Sage and Thyme Bistro", place: "Reno, NV",
      read: { ops: "Restaurant", tiv: 2_200_000, coast: 180, roof: 10, sprinklers: "yes", losses: 12_000 },
      app: "restaurant, 60 seats", audit: "Nothing changed since last year.",
    },
    {
      id: "r-kestrel", insured: "Kestrel Distribution", place: "Memphis, TN",
      read: { ops: "Dry goods warehouse", tiv: 19_000_000, coast: 340, roof: 9, sprinklers: "yes", losses: 80_000 },
      app: "storage of packaged goods",
      extra: [form("Second building opened in June. Values now $27,000,000.", "tiv", 27_000_000, 83)],
      truth: { tiv: 27_000_000 }, audit: "The second building is real. The renewal is over the desk's authority.",
    },
    {
      id: "r-whitby", insured: "Whitby Linen Service", place: "Columbus, OH",
      read: { ops: "Laundry", tiv: 4_100_000, coast: 470, roof: 12, sprinklers: "yes", losses: 18_000 },
      app: "linen laundry", dates: { losses: "2026-07-01" },
      truth: { losses: 290_000 }, audit: "The loss run was from July. A dryer fire in September took the total to $290,000.",
    },
    {
      id: "r-tansy", insured: "Tansy Street Storage", place: "Tucson, AZ",
      read: { ops: "Dry goods warehouse", tiv: 6_800_000, coast: 220, roof: 7, sprinklers: "yes", losses: 0 },
      app: "storage of household goods", conf: { ops: 90 },
      extra: [form("One bay now holds e-bike battery packs for a bike maker.", "ops", "Battery storage", 82)],
      truth: { ops: "Battery storage" }, audit: "Battery storage is a referral class.",
    },
    {
      id: "r-willow", insured: "Willow Court Toys", place: "Omaha, NE",
      read: { ops: "Retail shop", tiv: 1_700_000, coast: 950, roof: 14, sprinklers: "yes", losses: 3_000 },
      app: "toy shop", conf: { roof: 70 }, audit: "Nothing changed since last year.",
    },
    {
      id: "r-mapleton", insured: "Mapleton Chambers", place: "Rochester, MN",
      read: { ops: "Office", tiv: 7_900_000, coast: 990, roof: 11, sprinklers: "yes", losses: 0 },
      app: "offices let to law firms", conf: { sprinklers: 72 }, audit: "Nothing changed since last year.",
    },
    {
      id: "r-inkwell", insured: "Inkwell Press", place: "Knoxville, TN",
      read: { ops: "Print shop", tiv: 4_000_000, coast: 310, roof: 8, sprinklers: "yes", losses: 22_000 },
      app: "book printing",
      extra: [form("Values after the new press: $4,200,000.", "tiv", 4_200_000, 85)],
      truth: { tiv: 4_200_000 }, audit: "The new value is right. Both values renew.",
    },
    {
      id: "r-ember", insured: "Ember Row Smokehouse", place: "Kansas City, MO",
      read: { ops: "Restaurant", tiv: 2_600_000, coast: 670, roof: 9, sprinklers: "yes", losses: 820_000 },
      app: "barbecue restaurant", audit: "Two smoker fires this year. The decline is right.",
    },
    {
      id: "r-poppy", insured: "Poppyseed Baking", place: "Fargo, ND",
      read: { ops: "Bakery", tiv: 6_000_000, coast: 1300, roof: 6, sprinklers: "yes", losses: 40_000 },
      app: "wholesale bakery", audit: "Nothing changed since last year.",
    },
    {
      id: "r-shoreline", insured: "Shoreline Smiles", place: "Galveston, TX",
      read: { ops: "Dental practice", tiv: 1_400_000, coast: 2, roof: 8, sprinklers: "yes", losses: 0 },
      app: "dental practice", audit: "Nothing changed since last year.",
    },
  ] satisfies Spec[]
).map((s) => build(s, true));
