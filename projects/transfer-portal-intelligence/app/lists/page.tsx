import Link from "next/link";
import { sb } from "@/lib/db";
import { describeFilters, filtersToQuery } from "@/lib/filters";
import { listViews } from "@/lib/lists";
import { ok, searchAthletes } from "@/lib/queries";
import { view } from "@/lib/view";
import { Act } from "@/components/Act";
import { AthleteRow, when } from "@/components/format";
import { NoteEditor } from "@/components/NoteEditor";

export default async function Page() {
  const { vid, day } = await view();
  const lists = await listViews(vid, day);
  const notes = await (await sb()).from("notes").select("athlete_id, status, note").eq("visitor", vid).then(ok<{ athlete_id: string; status: string | null; note: string | null }>);
  const noteOf = new Map(notes.map((n) => [n.athlete_id, n]));
  const members = await Promise.all(lists.map((l) => searchAthletes(vid, day, l.filters, 1)));
  return (
    <>
      <h1>Smart lists</h1>
      <p className="lead">A smart list is a saved search. It updates itself as entries arrive and tells you who joined and who left since you last marked it seen. Save one from the filters on <Link href="/">Search</Link>, then advance the day.</p>
      {lists.length ? lists.map((l, i) => (
        <div className="card" key={l.id}>
          <div className="row" style={{ justifyContent: "space-between" }}>
            <div><h3 style={{ margin: 0 }}>{l.name}</h3><div className="chips">{describeFilters(l.filters).map((c) => <span className="chip" key={c}>{c}</span>)}</div></div>
            <div className="row">
              <Act url="/api/follow" body={{ kind: "list", ref: String(l.id), on: !l.followed }} label={l.followed ? "Following in feed" : "Follow in feed"} className="sec" />
              <Act url="/api/lists" body={{ action: "seen", id: l.id }} label="Mark as seen" className="sec" />
              <Act url="/api/lists" body={{ action: "delete", id: l.id }} label="Delete" className="warn" confirmText="Delete this list?" />
            </div>
          </div>
          <p><b>{l.total}</b> athletes now · last marked seen on {when(l.seen_day)} · <b>{l.joined.length}</b> joined, <b>{l.left.length}</b> left since</p>
          {l.joined.length ? <div><h3>Joined</h3>{l.joined.map((a) => <AthleteRow key={a.id} a={a} />)}</div> : null}
          {l.left.length ? <div><h3>Left</h3>{l.left.map((a) => <AthleteRow key={a.id} a={a} />)}</div> : null}
          <h3>Members (first {members[i].rows.length} of {members[i].total})</h3>
          {members[i].rows.map((a) => (
            <div key={a.id}>
              <AthleteRow a={a} />
              <NoteEditor athleteId={a.id} status={noteOf.get(a.id)?.status ?? null} note={noteOf.get(a.id)?.note ?? null} />
            </div>
          ))}
          <p><Link href={`/?${filtersToQuery(l.filters)}`}>Open this list in Search</Link></p>
        </div>
      )) : <div className="card"><p>No lists yet. Open <Link href="/?status=portal&position=CB&cls=JR">Search</Link>, set filters and use “Save list”.</p></div>}
    </>
  );
}
