import Link from "@/components/Link";
import { day, type SP } from "@/lib/askreal";
import { bestFirst, ruleAnswer } from "@/lib/ask";
import { claudeConfigured } from "@/lib/claude";
import { CONFERENCES, entryDate, statText } from "@/lib/domain";
import { describeFilters, filtersToQuery, type Filters } from "@/lib/filters";
import { parseQuery } from "@/lib/nl";
import { filtersFromParams, inches, searchAthletes, type AthleteCard } from "@/lib/queries";
import { read } from "@/lib/store";
import { playerHref, sampleSport, type Ctx } from "@/lib/ui";
import { Badge, Empty, Pos, Seg } from "@/components/kit/ui";
import { Answer } from "./Answer";
import { SAMPLE_EXAMPLES, Pager, SearchBox, Select, Tools } from "./Bits";
import { cap, posWord } from "@/components/study/words";
import { SaveSearch } from "./SaveSearch";

const one = (v: string | string[] | undefined) => String((Array.isArray(v) ? v[0] : v) ?? "");
const CLASS: [string, string][] = [["FR", "Freshman"], ["SO", "Sophomore"], ["JR", "Junior"], ["SR", "Senior"], ["GR", "Graduate"]];
const POS = { football: ["QB", "RB", "WR", "TE", "OL", "DL", "LB", "CB", "S"], basketball: ["PG", "SG", "SF", "PF", "C"] };
const SORTS: [string, string][] = [["best", "Best"], ["newest", "Newest"], ["heaviest", "Heaviest"], ["tallest", "Tallest"], ["name", "Name"]];

function order(rows: AthleteCard[], sort: string) {
  if (sort === "newest") return [...rows].sort((a, b) => (b.entry_day ?? -99) - (a.entry_day ?? -99));
  if (sort === "heaviest") return [...rows].sort((a, b) => b.weight - a.weight);
  if (sort === "tallest") return [...rows].sort((a, b) => b.height - a.height);
  if (sort === "name") return [...rows].sort((a, b) => a.last.localeCompare(b.last));
  return bestFirst(rows);
}

/** Every matching invented player, so that the order is over all of them. */
export async function allSample(vid: string, day: number, f: Filters): Promise<AthleteCard[]> {
  const first = await searchAthletes(vid, day, f, 1);
  const pages = Math.min(16, Math.ceil(first.total / 25));
  const rest = await Promise.all(Array.from({ length: Math.max(0, pages - 1) }, (_, i) => searchAthletes(vid, day, f, i + 2)));
  return [first, ...rest].flatMap((p) => p.rows);
}

export async function SampleSearch({ c, sp }: { c: Ctx; sp: SP }) {
  const ask = one(sp.ask).trim().slice(0, 300), edited = !!one(sp.edited);
  const parsed = ask ? await parseQuery(ask, c.vid) : null;
  const { ask: _a, edited: _e, sort: _s, page: _p, ...raw } = sp;
  const fresh = !ask && !edited;
  const sport = sampleSport(c.sport);
  const f: Filters = { ...(edited || !ask ? filtersFromParams(raw).filters : parsed!.filters), sport };
  if (fresh) f.status = ["portal"];
  const sort = SORTS.some(([k]) => k === one(sp.sort)) ? one(sp.sort) : "best";
  const [rows, board] = await Promise.all([allSample(c.vid, c.day, f), read("board")]);
  const sorted = order(rows, sort);
  const page = Math.min(Math.max(1, Number(one(sp.page)) || 1), Math.max(1, Math.ceil(sorted.length / 25)));
  const shown = sorted.slice((page - 1) * 25, page * 25);
  const said = ask ? ruleAnswer(ask, rows, rows.length, parsed?.unknown ?? []) : null;

  const href = (next: Filters, extra: Record<string, string> = {}) => {
    const u = new URLSearchParams(filtersToQuery({ ...next, sport: undefined }));
    u.set("edited", "1");
    if (ask) u.set("ask", ask);
    if (sort !== "best") u.set("sort", sort);
    for (const [k, v] of Object.entries(extra)) u.set(k, v);
    return `/coach/search?${u}`;
  };
  const chips = (Object.keys(f) as (keyof Filters)[]).filter((k) => k !== "sport" && f[k] !== undefined).map((k) => ({
    label: k === "position" ? f.position!.map((p) => cap(posWord(p, true))).join(" or ") : describeFilters({ [k]: f[k] } as Filters).join(", ").replace("status portal", "In the portal").replace(/\blb\b/, "pounds").replace(/^./, (x) => x.toUpperCase()),
    href: href({ ...f, [k]: undefined }),
  }));
  const suggested = (ask || chips.map((x) => x.label).join(", ") || "My search").replace(/^./, (x) => x.toUpperCase());

  return (
    <>
      <SearchBox ask={ask} examples={SAMPLE_EXAMPLES[c.sport]} />
      {said ? <Answer first={said} ask={claudeConfigured() && said.picks.length ? { question: ask, filters: filtersToQuery(f), world: "sample" } : null} onBoard={board.items.map((i) => i.id)} /> : null}
      <Tools chips={chips} save={!fresh && rows.length ? <SaveSearch key={ask + filtersToQuery(f)} suggested={suggested.slice(0, 60)} ask={edited ? "" : ask} params={filtersToQuery(f)} /> : null}>
        <form action="/coach/search" className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <input type="hidden" name="edited" value="1" />
          {ask ? <input type="hidden" name="ask" value={ask} /> : null}
          <Select name="position" label="Position" value={f.position?.join(",") ?? ""} options={POS[c.sport].map((p) => [p, cap(posWord(p))])} />
          <Select name="status" label="Where he is" value={f.status?.join(",") ?? ""} options={[["portal", "In the portal"], ["committed", "Committed"], ["rostered", "On a roster"]]} />
          <Select name="cls" label="Class" value={f.cls?.join(",") ?? ""} options={CLASS} />
          <Select name="elig_min" label="Years left, at least" value={f.elig_min !== undefined ? String(f.elig_min) : ""} options={[["1", "1"], ["2", "2"], ["3", "3"], ["4", "4"]]} />
          <Select name="conf" label="Conference" value={f.conf ?? ""} options={CONFERENCES.map((x) => [x.id, x.name])} />
          <Select name="agent" label="Agent" value={f.agent ?? ""} options={[["yes", "Has one"], ["no", "Has none"]]} />
          <label className="field">Weight, at least (pounds)<input key={`w${f.weight_min}`} name="weight_min" type="number" min={100} max={400} defaultValue={f.weight_min ?? ""} /></label>
          <label className="field">Height, at least (inches)<input key={`h${f.height_min}`} name="height_min" type="number" min={60} max={90} defaultValue={f.height_min ?? ""} /></label>
          <div className="col-span-2 flex flex-wrap gap-2 md:col-span-4"><button className="btn">Show players</button><Link href="/coach/search" className="btn-quiet inline-flex items-center">Start over</Link></div>
        </form>
      </Tools>
      {shown.length || !said ? <section className="card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex flex-wrap items-center gap-2">{rows.length} {rows.length === 1 ? "player" : "players"}{f.status?.join() === "portal" ? " in the portal" : ""} <Badge kind="sample">Invented</Badge></h2>
          <Seg label="Sort" items={SORTS.map(([k, label]) => ({ on: sort === k, label, href: href(f, { sort: k }) }))} />
        </div>
        {sort === "best" ? <p className="muted mt-1">Best means the production grade, then his main number.</p> : null}
        {shown.length ? (
          <ul className="mt-2">
            {shown.map((a) => (
              <li key={a.id} className="rowline grid grid-cols-[40px_minmax(0,1fr)] gap-x-3 gap-y-1 py-3 md:grid-cols-[40px_minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1fr)]">
                <span><Pos p={a.position} /></span>
                <div className="min-w-0">
                  <Link href={playerHref(a.id)} className="font-display text-[17px] font-bold">{a.first} {a.last}</Link>
                  <div className="muted">{a.status === "portal" ? `From ${a.origin_name ?? a.juco_school}` : a.cur_name ?? a.juco_school}</div>
                  <div className="text-[14px]">{CLASS.find(([k]) => k === a.cls)?.[1] ?? a.cls}, {inches(a.height)}, {a.weight} pounds</div>
                </div>
                <div className="col-start-2 md:col-start-auto"><b className="num font-display text-[17px]">{statText(a.stat_value, a.stat_label)}</b><div className="muted">{a.prod} production</div></div>
                <div className="col-start-2 md:col-start-auto text-[14px]">
                  <Badge kind={a.status === "portal" ? "portal" : a.status === "committed" ? "committed" : "rostered"}>{a.status === "portal" ? "In the portal" : a.status === "committed" ? "Committed" : "On a roster"}</Badge>
                  {a.entry_day != null && a.status !== "rostered" ? <div className="muted">Entered {day(entryDate(a.entry_day))}</div> : null}
                  <div className="muted">{a.elig_left} {a.elig_left === 1 ? "year" : "years"} left</div>
                </div>
              </li>
            ))}
          </ul>
        ) : <div className="mt-3"><Empty title="Nobody matches">Remove a filter above, or <Link href="/coach/search">start over</Link>.</Empty></div>}
        <Pager page={page} total={sorted.length} size={25} href={(n) => href(f, { page: String(n) })} />
      </section> : null}
    </>
  );
}
