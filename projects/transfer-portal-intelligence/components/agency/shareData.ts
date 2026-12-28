import { confirmed, forUs, isOurs, linkState, roster } from "@/lib/agency";
import { cardsByIds } from "@/lib/queries";
import { read } from "@/lib/store";
import { sampleSport, type Ctx } from "@/lib/ui";

export interface ShareParams { id?: string | string[]; t?: string; n?: string; made?: string }

/** What goes on a list: only clients who confirmed the agency themselves. */
export async function shareData(c: Ctx, sp: ShareParams) {
  const [r, me] = await Promise.all([roster(c), read("me")]);
  const ids = Object.keys(r.claims).filter((id) => isOurs(r.claims[id]));
  const all = (await cardsByIds(c.day, ids)).filter((a) => a.sport === sampleSport(c.sport)).sort((a, b) => a.last.localeCompare(b.last))
    .map((a) => { const claim = forUs(r.claims[a.id]); return { a, claim, me: me[a.id], state: linkState(claim, c.day) }; });
  const asked = [sp.id ?? []].flat();
  const chosen = all.filter((x) => confirmed(x.state) && (sp.made || asked.length ? asked.includes(x.a.id) : x.state !== "stale"));
  const title = String(sp.t ?? "").trim().slice(0, 80) || `Our ${c.sport} clients, ${c.sport === "basketball" ? "April" : "January"} 2027`;
  const note = String(sp.n ?? (sp.made ? "" : "Each of them has confirmed us himself. Write to me about any of them who has entered.")).slice(0, 400);
  const q = new URLSearchParams({ made: "1", s: c.sport, t: title, n: note });
  for (const x of chosen) q.append("id", x.a.id);
  return { all, chosen, title, note, path: `/share/preview?${q}` };
}
