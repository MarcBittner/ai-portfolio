import { COACH_PERSON, CLOSED, enteredPortal, fullName, isOurs, newThread, PROGRAM, REPLY, roster, AGENT_PERSON, threads } from "../agency";
import { MY_AGENCY } from "../priv";
import { athleteCard } from "../queries";
import { log, read, write, type Claim, type Thread } from "../store";
import { sampleSport, type Ctx } from "../ui";
import { Refused, text, type Op } from "./index";

async function invented(c: Ctx, id: unknown) {
  const key = text(id, 20);
  const card = /^a\d+$/.test(key) ? await athleteCard(c.vid, c.day, key) : null;
  if (!card || card.sport !== sampleSport(c.sport)) throw new Refused("That player is not in this season.");
  return card;
}
async function keep(c: Ctx, id: string, claim: Claim) {
  const all = await read("claims");
  await write(c, "claims", { ...all, [id]: claim });
}
async function save(c: Ctx, t: Thread) {
  const s = await read("threads");
  await write(c, "threads", { items: [...s.items.filter((x) => x.id !== t.id), t] });
}

export const agency: Record<string, Op> = {
  "claim.start": async (c, i) => {
    const card = await invented(c, i.id), r = await roster(c);
    if (isOurs(r.claims[card.id])) throw new Refused("He is already on your list.");
    const other = r.claims[card.id]?.agency ?? card.agent;
    await keep(c, card.id, { agency: MY_AGENCY, agencyDay: c.day, ...(other && other !== MY_AGENCY ? { disputedBy: other } : {}) });
    await log(c, AGENT_PERSON, "claim", `${MY_AGENCY} claimed ${fullName(card)}. He is asked to confirm.`, card.id);
    return {};
  },
  "claim.ask": async (c, i) => {
    const card = await invented(c, i.id), cl = (await roster(c)).claims[card.id];
    if (!isOurs(cl)) throw new Refused("He is not on your list.");
    await keep(c, card.id, { ...cl, agencyDay: c.day });
    await log(c, AGENT_PERSON, "claim", `${fullName(card)} was asked to confirm who speaks for him.`, card.id);
    return {};
  },
  "thread.start": async (c, i) => {
    const card = await invented(c, i.id), me = (await read("me"))[card.id];
    if (!enteredPortal(card, me)) throw new Refused(CLOSED);
    if (!(await threads(c)).items.some((t) => t.athleteId === card.id)) await save(c, { id: `th-${card.id}`, athleteId: card.id, subject: `About ${fullName(card)}`, between: [PROGRAM, MY_AGENCY], messages: [] });
    return {};
  },
  "message.send": async (c, i) => {
    const side: "coach" | "agency" = i.side === "coach" ? "coach" : "agency", body = text(i.text, 600);
    if (!body) throw new Refused("Write a message first.");
    const [{ items }, me] = await Promise.all([threads(c), read("me")]);
    const key = text(i.thread, 40);
    let t = items.find((x) => x.id === key);
    if (!t && side === "coach") {
      const who = await invented(c, key.replace(/^th-/, ""));
      t = newThread(who, (await roster(c)).claims[who.id]);
    }
    if (!t?.athleteId) throw new Refused("That conversation is not here any more.");
    const card = await invented(c, t.athleteId);
    if (!enteredPortal(card, me[card.id])) throw new Refused(CLOSED);
    const direct = t.between.includes(fullName(card));
    const reply = side === "coach" ? { from: direct ? "player" as const : "agency" as const, text: direct ? REPLY.player : REPLY.agency, day: c.day } : { from: "coach" as const, text: REPLY.coach, day: c.day };
    await save(c, { ...t, messages: [...t.messages, { from: side, text: body, day: c.day }, reply].slice(-40) });
    await log(c, side === "coach" ? COACH_PERSON : AGENT_PERSON, "message", `${side === "coach" ? PROGRAM : MY_AGENCY} wrote about ${fullName(card)}.`, card.id);
    return {};
  },
};
