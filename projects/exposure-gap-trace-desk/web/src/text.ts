import type { Fault, State } from "./api";

export const FILES: [string, string][] = [
  ["personnel.xml", "Personnel feed: who was where, and when (XML)"],
  ["samples.json", "Industrial hygiene feed: air samples by site (JSON)"],
  ["results.hl7", "Clinical feed: lab results by person (HL7 v2.5.1 ORU)"],
  ["sites.csv", "Sites with UTC offset and position (CSV)"],
  ["crosswalk.csv", "Feed code to site (CSV)"],
];

export const STOPS: Record<string, string> = { sent: "Sent", gateway: "Gateway", translate: "Translator", match: "Matching", load: "Load" };

export const FAULTS: Record<string, { title: string; options: Record<string, [string, string]> }> = {
  count: {
    title: "The gateway cuts long batches and answers 200 OK",
    options: {
      TAKE: ["Take what arrives", "Runs today"],
      REFUSE: ["Compare the count, refuse a short batch", "The sender sends it again in smaller parts"],
    },
  },
  id: {
    title: "The translator turns person IDs into numbers",
    options: {
      NUMBER: ["Read the ID as a number", "Runs today"],
      BIRTH: ["Match the last four digits and the birth date", "Needs no change in the translator"],
      TEXT: ["Keep the ID as text, 10 characters", "Changes the translator's field type"],
    },
  },
  day: {
    title: "The stay is compared with the day in UTC",
    options: {
      UTC: ["Use the day in UTC", "Runs today"],
      WIDE: ["Accept one day more on both sides", "Needs no site offsets"],
      LOCAL: ["Use the day at the site", "Reads the UTC offset of the site"],
    },
  },
  order: {
    title: "An older version replaces a correction",
    options: {
      ARRIVAL: ["The last to arrive wins", "Runs today"],
      VERSION: ["The highest version wins", "A late first report is skipped"],
    },
  },
};

export function faultTitle(f: Fault): string {
  return f.key === "site" ? `Feed code ${f.code} has no fitting line in the crosswalk` : FAULTS[f.key].title;
}

export const STATES: Record<State | "RISK", string> = {
  OK: "In the record", MISSING: "Missing", OLD: "Old version", WRONG: "In the wrong person's record", RISK: "Your rules would add it to the wrong person",
};

export const many = (n: number, one: string, more = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : more}`;
