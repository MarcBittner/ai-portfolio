import { CHANNELS, type Agent, type Channel, type Check, type Copy, type Listing, type Version } from "./shared.js";

const FAIR_HOUSING = [
  "perfect for families", "family-friendly", "great for kids", "no kids", "safe neighborhood", "safe neighbourhood",
  "exclusive community", "bachelor", "young professionals", "empty nesters", "walk to church", "christian", "able-bodied",
];

const words = (copy: Copy) => Object.values(copy).join("\n");
const has = (text: string, phrase: string) =>
  /^\W+$/.test(phrase)
    ? text.includes(phrase)
    : new RegExp(`(?<![a-z])${phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![a-z])`, "i").test(text);

function numbers(text: string): number[] {
  return [...text.matchAll(/\$?\d[\d,]*(\.\d+)?\s?([km](?![a-z]))?/gi)].map((m) => {
    const n = Number(m[0].replace(/[$,km\s]/gi, ""));
    const unit = (m[2] ?? "").toLowerCase();
    return unit === "m" ? n * 1_000_000 : unit === "k" ? n * 1000 : n;
  });
}

export function runChecks(copy: Copy, channel: Channel, agent: Agent, listing: Listing, version: Version): Check[] {
  const text = words(copy);
  const known = new Set([
    listing.price, listing.beds, listing.baths, listing.sqft,
    ...numbers([listing.address, listing.openHouse, ...listing.features, agent.story].join(" ")),
  ]);
  const invented = numbers(text).filter((n) => !known.has(n));
  const risky = FAIR_HOUSING.filter((p) => has(text, p));
  const banned = agent.never.filter((p) => has(text, p));
  const long = Object.entries(CHANNELS[channel].limits).filter(([f, max]) => (copy[f] ?? "").length > max);
  const blank = Object.keys(CHANNELS[channel].fields).filter((f) => !(copy[f] ?? "").trim());
  const low = text.toLowerCase();
  const inText = (list: string[]) => list.filter((d) => low.includes(d.toLowerCase()));
  const own = inText([...agent.phrases, agent.signoff]);
  const home = inText(listing.features);

  const checks: Check[] = [
    { id: "complete", label: "Every field filled", ok: !blank.length, detail: blank.length ? `Empty: ${blank.join(", ")}` : "All fields have text" },
    { id: "facts", label: "Numbers match the listing", ok: !invented.length, detail: invented.length ? `Not in the listing: ${invented.join(", ")}` : "No number that the listing does not have" },
    { id: "fair", label: "Fair housing wording", ok: !risky.length, detail: risky.length ? `Remove: ${risky.join(", ")}` : "No phrase from the screening list" },
    { id: "never", label: "Words the agent never uses", ok: !banned.length, detail: banned.length ? `Uses: ${banned.join(", ")}` : "None used" },
    { id: "length", label: "Channel length limits", ok: !long.length, detail: long.length ? long.map(([f, max]) => `${f} is ${copy[f].length} of ${max}`).join("; ") : "Within limits" },
  ];
  // Ads and page titles are too short to carry a personal detail.
  if (channel === "social" || channel === "email") {
    checks.push({
      id: "personal", label: "Sounds like this agent", ok: own.length > 0 && home.length > 0,
      detail: own.length && home.length ? `Uses: ${[...own, ...home].slice(0, 3).join(", ")}`
        : `Needs one of the agent's phrases and one listing feature${version === "v1" ? " (v1 is not given the phrases)" : ""}`,
    });
  }
  if (channel === "social") {
    const loose = (copy.hashtags ?? "").split(/\s+/).filter((t) => t && !/^#[A-Za-z0-9_]+$/.test(t));
    checks.push({ id: "tags", label: "Hashtags are usable", ok: !loose.length, detail: loose.length ? "Each tag must start with # and be separated by a space" : "Every tag starts with #" });
  }
  return checks;
}

export const passed = (checks: Check[]) => checks.every((c) => c.ok);
