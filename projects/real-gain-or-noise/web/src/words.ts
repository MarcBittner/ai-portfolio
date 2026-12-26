import type { Checks, Result } from "./api.ts";

export const CHECKS: { key: keyof Checks; name: string; press: string; asks: string }[] = [
  { key: "dropped", name: "Count the runs that crashed", press: "Run check 1: count the runs that crashed", asks: "Did the harness score only the runs that came back?" },
  { key: "copies", name: "Take out copied cases", press: "Run check 2: take out copied cases", asks: "Were test cases also used as examples while building?" },
  { key: "groups", name: "Stop counting repeats as proof", press: "Run check 3: stop counting repeats as proof",
    asks: "Are 3 runs of one case, or 5 cases of one supplier, really separate evidence?" },
  { key: "price", name: "Price the mistakes", press: "Run check 4: price the mistakes", asks: "Is a better score worth what it costs to run?" },
];

export const euro = (x: number, digits = 2) =>
  `${x < 0 ? "−" : ""}€${Math.abs(x).toLocaleString("en-GB", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
export const signed = (x: number, digits = 2) => (x > 0 ? "+" : "") + euro(x, digits);

/** The gap to the pick as a range, in the reader's direction: more or less money than the pick. */
export function gap(diff: number, half: number | null | undefined): string {
  return half == null ? signed(diff) : `${signed(diff - half)} to ${signed(diff + half)}`;
}

export function under(r: Result, on: number): string {
  const a = r.advice, pick = r.approaches.find((x) => x.name === a.pick);
  if (a.status === "none") return "Each approach misses at least one limit. The table shows which one.";
  if (a.status === "score") {
    if (on === 0) return `${pick!.right}% right, going by the run log as it stands. No check has been run yet.`;
    return `${pick!.right}% right, and inside the limits so far. ${4 - on} of 4 checks still to run.`;
  }
  const price = `${pick!.right}% right, ${euro(pick!.total)} a case all in. No other approach within the limits is proven cheaper.`;
  if (a.status === "build") return `${price} Every limit is met with room to spare for chance.`;
  return price;
}

export function nextStep(r: Result): string[] {
  const a = r.advice;
  return a.open.map((b) => {
    if (b.key === "critical") {
      return `${b.text}: not proven, it ${b.need}. ` + (a.clean_cases_needed
        ? `${a.clean_cases_needed.toLocaleString("en-GB")} more cases without a further critical mistake would settle it.`
        : "No test of a sensible size can settle a limit this low.");
    }
    return `${b.text}: not proven, ${b.need.startsWith("could") ? `it ${b.need}` : b.need}.`;
  });
}
