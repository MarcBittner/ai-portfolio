import { z } from "zod";
import { CHANNELS, type Agent, type Channel, type Check, type Copy, type Listing, type Version } from "./shared.js";

export interface Brief { agent: Agent; listing: Listing; channel: Channel; version: Version }

export function schemaFor(channel: Channel) {
  return z.object(Object.fromEntries(Object.keys(CHANNELS[channel].fields).map((f) => [f, z.string().trim().min(1)]))).strict();
}

export function prompt({ agent, listing, channel, version }: Brief, fix: Check[] = []) {
  const spec = CHANNELS[channel];
  const shape = Object.keys(spec.fields).map((f) => `"${f}": string (max ${(spec.limits as Record<string, number>)[f]} characters)`).join(", ");
  const system = [
    `You write a ${spec.label.toLowerCase()} for a real estate agent about one listing.`,
    `Reply with one JSON object and nothing else: {${shape}}.`,
    "Use only facts given. Never describe who should live there. Invent no numbers.",
  ].join("\n");
  const user = [
    `Listing: ${listing.address}, ${listing.neighborhood}. $${listing.price.toLocaleString("en-US")}. ${listing.beds} bed, ${listing.baths} bath, ${listing.sqft} sq ft.`,
    `Features: ${listing.features.join("; ")}. Open house: ${listing.openHouse}.`,
    ...(version === "v2"
      ? [`Agent: ${agent.name}. Voice: ${agent.voice}`, `Use at least one of these phrases: ${agent.phrases.join(", ")}.`,
         `Never use: ${agent.never.join(", ")}.`, `Background: ${agent.story}`, `Sign off: ${agent.signoff}`]
      : []),
    ...(fix.length ? [`Your last draft failed these checks. Fix them: ${fix.map((c) => `${c.label}: ${c.detail}`).join(" | ")}`] : []),
  ].join("\n");
  return { system, user };
}

const money = (n: number) => `$${n.toLocaleString("en-US")}`;
const fit = (parts: string[], max: number, join = " ") =>
  parts.reduce((out, p) => (out && `${out}${join}${p}`.length > max ? out : out ? `${out}${join}${p}` : p), "").slice(0, max);
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

/** The writer used when no model answers: fixed templates filled from the same inputs a prompt would get. */
export function templateWriter({ agent, listing: l, channel, version }: Brief): Copy {
  const facts = `${l.beds} bed, ${l.baths} bath, ${l.sqft} sq ft, ${money(l.price)}.`;
  const branded = version === "v2";
  const hook = branded ? `${cap(agent.phrases[1])}: ${l.address}.` : `New listing: ${l.address}.`;
  const colour = branded ? `The ${l.features[0]} and the ${l.features[1]} are the reason to come.` : "Schedule a showing today.";
  const open = `Open house ${l.openHouse}.`;
  const sign = branded ? agent.signoff : "Contact us to learn more.";
  switch (channel) {
    case "social":
      return { caption: fit([hook, colour, facts, open, sign], 600), hashtags: `#${l.neighborhood.replace(/\s/g, "")} #JustListed` };
    case "email":
      return {
        subject: fit([branded ? `${l.address}: ${l.features[0]}` : `New listing in ${l.neighborhood}`], 60),
        body: fit(["Hello,", hook, colour, ...(branded ? [`It has ${agent.phrases[0]} appeal, and I mean that.`] : []), facts, open, sign], 900, "\n\n"),
      };
    case "ad":
      return {
        headline: fit([`${l.beds} bed in ${l.neighborhood}`], 30),
        description: fit([`${money(l.price)}.`, branded ? `${cap(l.features[0])}.` : "View photos.", open], 90),
      };
    case "seo":
      return {
        title: fit([l.address, `| ${l.beds} bed in ${l.neighborhood}`], 60),
        meta: fit([facts, branded ? `${cap(l.features.join(", "))}.` : "See photos and details.", open], 155),
      };
  }
}
