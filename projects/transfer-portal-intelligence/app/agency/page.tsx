import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { ClientList, type ClientRow } from "@/components/agency/ClientList";
import { Card, Head, Pos, SampleTag } from "@/components/kit/ui";
import { forUs, fullName, isOurs, roster, school, threads } from "@/lib/agency";
import { MY_AGENCY } from "@/lib/priv";
import { cardsByIds, searchAthletes } from "@/lib/queries";
import { read } from "@/lib/store";
import { ctx, sampleSport } from "@/lib/ui";

export default async function Page({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  const q = String(sp.q ?? "").trim().slice(0, 60);
  const [r, t, me] = await Promise.all([roster(c), threads(c), read("me")]);
  const ids = Object.keys(r.claims).filter((id) => isOurs(r.claims[id]));
  const [cards, found] = await Promise.all([cardsByIds(c.day, ids), q ? searchAthletes(c.vid, c.day, { sport: sampleSport(c.sport), q }, 1) : null]);
  const rows: ClientRow[] = cards.filter((a) => a.sport === sampleSport(c.sport)).sort((a, b) => a.last.localeCompare(b.last))
    .map((a) => ({ a, claim: forUs(r.claims[a.id]), me: me[a.id], thread: t.items.find((x) => x.athleteId === a.id) }));
  return (
    <div className="stack">
      <Head title="My clients" lead={`You work for ${MY_AGENCY}. Which of your clients need you today?`}><SampleTag /><Link className="btn2 btn-sm" href="#claim">Claim a new client</Link></Head>
      <ClientList rows={rows} today={c.day} />
      <Card title="Claim a new client" id="claim">
        <form action="/agency#claim" className="flex flex-wrap items-end gap-3">
          <label className="field">His name<input name="q" defaultValue={q} placeholder="First or last name" required /></label>
          <button className="btn" type="submit">Search</button>
        </form>
        <p className="muted mt-2">This asks him whether you speak for him. Nothing counts until he says yes.</p>
        {found ? found.rows.length ? (
          <ul className="mt-3">
            {found.rows.slice(0, 8).map((a) => (
              <li key={a.id} className="rowline flex flex-wrap items-center justify-between gap-3 py-2.5">
                <span className="flex min-w-0 items-center gap-3"><Pos p={a.position} /><span><span className="block font-semibold">{fullName(a)}</span><span className="muted">{school(a)}</span></span></span>
                {isOurs(r.claims[a.id]) ? <span className="muted">On your list</span> : <Act op="claim.start" input={{ id: a.id }} label="Ask him" />}
              </li>
            ))}
            {found.total > 8 ? <li className="muted pt-2">{found.total} players match. Type more of the name.</li> : null}
          </ul>
        ) : <p className="mt-3">No {c.sport} player of that name. Check the spelling, or try the last name only.</p> : null}
      </Card>
    </div>
  );
}
