import Link from "next/link";
import { notFound } from "next/navigation";
import { dayDate, statText } from "@/lib/domain";
import { inches, profile } from "@/lib/queries";
import { view } from "@/lib/view";
import { StatusBadge, when } from "@/components/format";
import { NoteEditor } from "@/components/NoteEditor";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { vid, day } = await view();
  if (!/^a\d{4}$/.test(id)) notFound();
  const p = await profile(vid, day, id);
  if (!p) notFound();
  const c = p.card;
  return (
    <>
      <p className="muted"><Link href="/">← Search</Link></p>
      <h1>{c.first} {c.last} <StatusBadge s={c.status} /></h1>
      <p className="lead">{c.sport} · {c.position} · {c.cls} · {inches(c.height)}, {c.weight} lb · {c.home_town} · {c.elig_left} {c.elig_left === 1 ? "year" : "years"} of eligibility left (simplified rule){p.redshirt ? " · redshirt year used" : ""}</p>
      <div className="stats">
        <div className="stat"><b>{c.status === "committed" ? c.cur_name : c.status === "portal" ? "In portal" : c.cur_name ?? c.juco_school}</b>{c.status === "committed" ? `from ${c.origin_name ?? c.juco_school}` : c.status === "portal" ? `from ${c.origin_name ?? c.juco_school}` : "Current school"}</div>
        <div className="stat"><b>{c.prod}</b>{statText(c.stat_value, c.stat_label)} (latest season)</div>
        <div className="stat"><b>{c.agent ?? "None on file"}</b>Agent representation</div>
        <div className="stat"><b>{c.entry_day !== null ? when(c.entry_day) : "Not in portal"}</b>Portal entry</div>
      </div>
      <div className="two">
        <div className="card">
          <h3>Timeline</h3>
          {p.timeline.length ? (
            <ul className="timeline">{p.timeline.map((t, i) => <li key={i}><span className="muted">{when(t.day)}</span> · {t.text}</li>)}</ul>
          ) : <p className="muted">No portal activity yet. On the roster of {c.cur_name}.</p>}
        </div>
        <div className="card">
          <h3>Stats by season</h3>
          <div className="scroll"><table><thead><tr><th>Season</th><th>Source</th><th>Games</th><th>Stat</th></tr></thead><tbody>
            {p.stats.map((s) => <tr key={s.season}><td>{s.season}</td><td>{s.source === "juco" ? "JUCO feed" : "Roster feed"}</td><td>{s.games}</td><td>{statText(s.stat_value, s.stat_label)}</td></tr>)}
          </tbody></table></div>
        </div>
      </div>
      <div className="card">
        <h3>Your note and status</h3>
        <NoteEditor athleteId={c.id} status={p.note?.status ?? null} note={p.note?.note ?? null} />
      </div>
      <div className="card">
        <h3>Where each field came from</h3>
        <p className="muted">The platform value follows a fixed rule: roster feed beats portal feed beats JUCO feed beats high school feed, then newest. The source listed first is the one used. School names are written in full. A field is flagged when the trusted feeds disagree.</p>
        <div className="scroll"><table><thead><tr><th>Field</th><th>Platform value</th><th>Sources (feed, date, value)</th><th></th></tr></thead><tbody>
          {p.fields.map((f) => (
            <tr key={f.field}>
              <td>{f.field}</td><td><b>{f.platform}</b></td>
              <td>{f.sources.length ? f.sources.map((s, i) => <div key={i}>{s.feed} · {dayDate(s.day)} · {s.value}</div>) : <span className="muted">No source row yet</span>}</td>
              <td>{f.conflict ? <span className="conf">Sources disagree</span> : ""}</td>
            </tr>
          ))}
        </tbody></table></div>
      </div>
    </>
  );
}
