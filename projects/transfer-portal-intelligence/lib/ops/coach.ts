import { memberIds, stored } from "@/components/find/lists";
import { fromParams, toParams } from "../askreal";
import { sb } from "../db";
import { validateFilters } from "../filters";
import { createList, deleteList, LIST_CAP, markSeen } from "../lists";
import { sampleSport } from "../ui";
import { Refused, type Op } from "./index";

const t = (v: unknown, max = 200) => String(v ?? "").trim().slice(0, max);
const query = (v: unknown) => Object.fromEntries(new URLSearchParams(t(v, 1000)));

export const coach: Record<string, Op> = {
  "list.save": async (c, i) => {
    const name = t(i.name, 60);
    if (!name) throw new Refused("Give the list a name.");
    if (c.world === "sample") {
      const err = await createList(c.vid, c.day, name, { ...validateFilters(query(i.params)).filters, sport: sampleSport(c.sport) });
      if (err) throw new Refused(err);
      return {};
    }
    const f = fromParams(query(i.params));
    if (!toParams(f).toString()) throw new Refused("Pick at least one filter before saving a list.");
    if ((await stored(c.vid)).length >= LIST_CAP) throw new Refused(`You have ${LIST_CAP} lists. Delete one first.`);
    const w = await (await sb()).from("lists").insert({ visitor: c.vid, name, filters: { real: true, sport: c.sport, law: c.law, ask: t(i.ask, 300), params: toParams(f).toString() }, seen_ids: await memberIds(f, c.sport, c.law), seen_day: c.day });
    if (w.error) throw new Error(w.error.message);
    return {};
  },
  "list.seen": async (c, i) => {
    const l = (await stored(c.vid)).find((x) => x.id === Number(i.id));
    if (!l) return {};
    if (!l.filters.real) { await markSeen(c.vid, c.day, l.id); return {}; }
    const ids = await memberIds(fromParams(query(l.filters.params)), c.sport, c.law);
    const w = await (await sb()).from("lists").update({ seen_ids: ids, seen_day: c.day, filters: { ...l.filters, law: c.law } }).eq("id", l.id).eq("visitor", c.vid);
    if (w.error) throw new Error(w.error.message);
    return {};
  },
  "list.delete": async (c, i) => { await deleteList(c.vid, Number(i.id) || 0); return {}; },
};
