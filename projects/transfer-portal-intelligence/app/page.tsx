import Link from "next/link";
import { redirect } from "next/navigation";
import { CLASSES, CONFERENCES, SCHOOLS, SPORTS, STATES, STATUSES, ALL_POSITIONS } from "@/lib/domain";
import { describeFilters, filtersToQuery, impossiblePosition, PRODS } from "@/lib/filters";
import { parseQuery } from "@/lib/nl";
import { PAGE, countAthletes, filtersFromParams, pageOf, searchAthletes } from "@/lib/queries";
import { view } from "@/lib/view";
import { AthleteRow } from "@/components/format";
import { SaveList } from "@/components/SaveList";
import { AskAnswer } from "@/components/AskAnswer";

type SP = Record<string, string | string[] | undefined>;
const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";
const examples = ["junior corners from Texas still uncommitted", "basketball guards with an agent", "quarterbacks with 2 years left in the Tri-River Conference", "elite pitchers taller than 6'3\"", "best available left tackle over 300 pounds"];
const HEIGHTS = Array.from({ length: 25 }, (_, i) => 66 + i);

export default async function Page({ searchParams }: { searchParams: Promise<SP> }) {
  const sp = await searchParams;
  const { vid, day } = await view();
  const ask = one(sp.ask).trim();
  if (ask) {
    const r = await parseQuery(ask, vid);
    const u = new URLSearchParams(filtersToQuery(r.filters));
    u.set("via", r.tierNote);
    u.set("asked", ask.slice(0, 200));
    if (r.unknown.length) u.set("unk", r.unknown.join(","));
    if (r.rejected.length) u.set("note", r.rejected.join(" | ").slice(0, 400));
    redirect(`/?${u.toString()}`);
  }
  const { filters: f, rejected } = filtersFromParams(sp);
  const total = await countAthletes(vid, day, f);
  const page = pageOf(one(sp.page), total);
  const { rows } = await searchAthletes(vid, day, f, page);
  const chips = describeFilters(f);
  const q = filtersToQuery(f);
  const asked = one(sp.asked);
  const unk = one(sp.unk);
  const note = one(sp.note);
  const sel = (k: keyof typeof f) => { const v = f[k]; return Array.isArray(v) ? v[0] : (v as string | number | undefined); };
  return (
    <>
      <h1>Search</h1>
      <p className="intro">For college coaches: find replacements when players transfer.</p>
      <p className="lead">Start by pressing one of the questions under Ask AI. It sets the filters, reads the matches and names the best fits. Then press <b>Advance one day</b> at the top to see new entries, commitments and roster listings arrive. All athletes and schools are invented.</p>
      <form className="card" method="get">
        <div className="row">
          <label style={{ flex: "1 1 320px" }}>Ask AI
            <input name="ask" placeholder={examples[0]} maxLength={300} />
          </label>
          <button type="submit">Ask</button>
        </div>
        <div className="muted" style={{ marginTop: 6 }}>Try: {examples.map((e, i) => <span key={e}><Link href={`/?ask=${encodeURIComponent(e)}`}>{e}</Link>{i < examples.length - 1 ? " · " : ""}</span>)}</div>
      </form>
      {asked ? (
        <div className="card">
          <b>You asked:</b> “{asked}”
          <div className="chips">{chips.length ? chips.map((c) => <span className="chip" key={c}>{c}</span>) : <span className="muted">No filters recognised.</span>}</div>
          <AskAnswer question={asked} filters={q} />
          {unk ? <div className="muted">Not in this data: {unk.split(",").map((t) => <span className="chip x" key={t}>{t}</span>)}</div> : null}
          <div className="muted">Filters set by: {one(sp.via)}</div>
        </div>
      ) : null}
      {rejected.length || note ? (
        <div className="card"><b>Not applied:</b>{(rejected.length ? rejected : note.split(" | ")).map((r) => <div className="muted" key={r}>{r}</div>)}</div>
      ) : null}
      <form className="card" method="get">
        <div className="row">
          <label>Name<input name="q" defaultValue={f.q ?? ""} maxLength={40} /></label>
          <label>Sport<select name="sport" defaultValue={f.sport ?? ""}><option value="">Any</option>{SPORTS.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label>Position<select name="position" defaultValue={sel("position") as string ?? ""}><option value="">Any</option>{ALL_POSITIONS.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label>Class<select name="cls" defaultValue={sel("cls") as string ?? ""}><option value="">Any</option>{CLASSES.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label>Eligibility left (years, min)<select name="elig_min" defaultValue={f.elig_min ?? ""}><option value="">Any</option>{[1, 2, 3, 4].map((n) => <option key={n}>{n}</option>)}</select></label>
          <label>Conference<select name="conf" defaultValue={f.conf ?? ""}><option value="">Any</option>{CONFERENCES.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
          <label>School<select name="school" defaultValue={f.school ?? ""}><option value="">Any</option>{SCHOOLS.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
          <label>Home state<select name="state" defaultValue={sel("state") as string ?? ""}><option value="">Any</option>{Object.entries(STATES).map(([c, n]) => <option key={c} value={c}>{n}</option>)}</select></label>
          <label>Status<select name="status" defaultValue={sel("status") as string ?? ""}><option value="">Any</option>{STATUSES.map((s) => <option key={s} value={s}>{s === "portal" ? "In portal (uncommitted)" : s}</option>)}</select></label>
          <label>Height min<select name="height_min" defaultValue={f.height_min ?? ""}><option value="">Any</option>{HEIGHTS.map((h) => <option key={h} value={h}>{Math.floor(h / 12)}&apos;{h % 12}&quot;</option>)}</select></label>
          <label>Height max<select name="height_max" defaultValue={f.height_max ?? ""}><option value="">Any</option>{HEIGHTS.map((h) => <option key={h} value={h}>{Math.floor(h / 12)}&apos;{h % 12}&quot;</option>)}</select></label>
          <label>Weight min (lb)<input name="weight_min" type="number" min={100} max={400} defaultValue={f.weight_min ?? ""} style={{ width: 100 }} /></label>
          <label>Key stat min<input name="stat_min" type="number" min={0} max={10000} defaultValue={f.stat_min ?? ""} style={{ width: 100 }} /></label>
          <label>Production<select name="prod" defaultValue={sel("prod") as string ?? ""}><option value="">Any</option>{PRODS.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label>Agent<select name="agent" defaultValue={f.agent ?? ""}><option value="">Any</option><option value="yes">Has an agent</option><option value="no">No agent</option></select></label>
          <button type="submit">Apply filters</button>
          <Link href="/">Clear</Link>
        </div>
        <div className="muted" style={{ marginTop: 6 }}>Key stat is the latest season&apos;s main stat for the position, so the unit differs by position (shown on each row).</div>
      </form>
      {chips.length ? <div className="card"><SaveList filters={f as Record<string, unknown>} /></div> : null}
      <div className="card">
        <div className="muted" style={{ marginBottom: 6 }}>{total.toLocaleString()} athletes match · {rows.length ? `showing ${(page - 1) * PAGE + 1}–${(page - 1) * PAGE + rows.length}` : "none to show"}</div>
        {rows.length ? rows.map((a) => <AthleteRow key={a.id} a={a} />) : <p>{impossiblePosition(f) ?? "No athletes match these filters on this day. Advance the day or clear a filter."}</p>}
        <div className="pager">
          {page > 1 ? <Link href={`/?${q}${q ? "&" : ""}page=${page - 1}`}>← Previous</Link> : null}
          {page * PAGE < total ? <Link href={`/?${q}${q ? "&" : ""}page=${page + 1}`}>Next →</Link> : null}
        </div>
      </div>
    </>
  );
}
