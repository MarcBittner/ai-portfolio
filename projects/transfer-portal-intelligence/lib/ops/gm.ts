import { planKey, plans, portal, savePlans } from "../gm";
import { usd } from "../priv";
import { log } from "../store";
import { Refused, type Op } from "./index";

export const gm: Record<string, Op> = {
  "gm.plan.sign": async (c, i) => {
    const key = planKey(i.plan), offer = Math.round(Number(i.offer));
    if (!Number.isFinite(offer) || offer < 5 || offer > 5000) throw new Refused("Set an offer between $5K and $5.00M.");
    const [pool, all] = await Promise.all([portal(c), plans(c)]);
    const man = pool.find((m) => m.id === String(i.id));
    if (!man) throw new Refused("He is no longer in the portal.");
    const rest = all[key].filter((s) => s.id !== man.id);
    if (rest.length >= 12) throw new Refused("A plan holds 12 signings. Take one out first.");
    await savePlans(c, { ...all, [key]: [...rest, { id: man.id, offer }] });
    await log(c, "You", "plan", `${man.name} put in Plan ${key} at ${usd(offer)}.`, null);
    return {};
  },
  "gm.plan.remove": async (c, i) => {
    const key = planKey(i.plan), all = await plans(c);
    await savePlans(c, { ...all, [key]: all[key].filter((s) => s.id !== String(i.id)) });
    return {};
  },
};
