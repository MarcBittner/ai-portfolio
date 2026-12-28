import Link from "@/components/Link";
import { chips, day, find, fromParams, parseFor, ruleSay, toParams, CLASS_NAME, early, posName, type SP } from "@/lib/askreal";
import { claudeConfigured } from "@/lib/claude";
import { clockFact, REPORTED, REPORTED_BEFORE_WINDOW, transferFact } from "@/lib/law";
import { feet, LEVELS, POSITIONS_REAL, realTeams, stat, type RCard } from "@/lib/real";
import { STATE_NAMES, type Find, type Parsed } from "@/lib/rnl";
import { read } from "@/lib/store";
import { playerHref, teamHref, type Ctx } from "@/lib/ui";
import { Empty, Pos, Seg } from "@/components/kit/ui";
import { Answer } from "./Answer";
import { EXAMPLES, Pager, SearchBox, Select, Tools } from "./Bits";
import { SaveSearch } from "./SaveSearch";
import { SwitchSport } from "./SwitchSport";

const one = (v: string | string[] | undefined) => String((Array.isArray(v) ? v[0] : v) ?? "");

export function moved(n: number | null) {
  return n == null ? "Earlier moves unknown" : n === 0 ? "No earlier move seen" : n === 1 ? "Moved once" : n === 2 ? "Moved twice" : `Moved ${n} times`;
}
export function where(c: RCard) {
  if (c.status === "portal" && REPORTED_BEFORE_WINDOW(c.sport, c.status_date)) return `Reported ${day(c.status_date!)}`;
  if (c.status === "portal") return c.status_date ? `In the portal since ${day(c.status_date)}` : "In the portal";
  if (c.status === "moved") return "At a new school";
  return "On the roster, not in the portal";
}

/** How much he played, which is also what the default order goes by. */
function played(c: RCard, starts: number | undefined, was?: string): [number, string] | null {
  const n = (x: number, one: string, many: string): [number, string] => [x, x === 1 ? one : many];
  if (c.sport === "basketball") return c.gs ? n(c.gs, "start this season", "starts this season") : c.gp ? n(c.gp, "game this season", "games this season") : null;
  const at = was ? ` at ${was}` : "";
  return starts ? n(starts, `start in 2025${at}`, `starts in 2025${at}`) : null;
}
function Row({ c, law, starts, was }: { c: RCard; law: Ctx["law"]; starts: number | undefined; was?: string }) {
  const signed = law === "signed", free = signed ? transferFact(c.moves, law, c.cls) : null, clock = signed ? clockFact(c.clock_left, c.cls, law) : null;
  const main = played(c, starts, was), number = c.stat_label && !/started/i.test(c.stat_label) ? stat(c) : null;
  return (
    <li className="rowline grid grid-cols-[40px_minmax(0,1fr)] gap-x-3 gap-y-0.5 py-3 md:grid-cols-[40px_minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1fr)]">
      <span>{c.pos ? <Pos p={c.pos} /> : null}</span>
      <div className="min-w-0">
        <Link href={playerHref(c.id)} className="font-display text-[17px] font-bold">{c.name}</Link>
        <div className="muted"><Link href={teamHref(c.team_id)}>{c.team_name}</Link>{c.conference ? `, ${c.conference}` : ""}</div>
        <div className="text-[14px]">{[c.cls ? CLASS_NAME[c.cls] ?? c.cls : "Class unknown", feet(c.height) ?? "height unknown", c.weight ? `${c.weight} pounds` : "weight unknown"].join(", ")}</div>
      </div>
      <div className="col-start-2 text-[14px] md:col-start-auto">
        {main ? <div><b className="num font-display text-[19px] leading-tight">{main[0]}</b> {main[1]}</div> : <div className="text-muted">{c.sport === "football" ? "No starts in 2025 on record" : "No games on record"}</div>}
        {number ? <div className="muted">{number.toLowerCase()}{c.sport === "football" ? " in 2026" : ""}</div> : null}
      </div>
      <div className="col-start-2 text-[14px] md:col-start-auto">
        <div className="font-semibold">{where(c)}</div>
        <div className="muted">{moved(c.moves)}</div>
        {free ? <div className={free.tone === "good" ? "font-semibold text-pine" : "text-muted"}>Free transfer: {free.value.toLowerCase()}</div> : null}
        {clock ? <div className="text-calc">{clock.value === "Unknown" ? "Years left: unknown" : `Likely ${clock.value.toLowerCase()}${c.sport === "basketball" ? ", this season included" : ""}`}</div> : null}
      </div>
    </li>
  );
}

export async function RealSearch({ c, sp }: { c: Ctx; sp: SP }) {
  const ask = one(sp.ask).trim().slice(0, 300), edited = !!one(sp.edited);
  const teams = await realTeams(c.sport);
  const parsed: Parsed = ask ? await parseFor(ask, c.sport, c.law) : { f: {}, notes: [], unused: [] };
  const fresh = !ask && !edited;
  let f: Find = edited || !ask ? fromParams(sp) : parsed.f;
  if (fresh && c.sport === "football") f = { status: ["portal"], ...f };
  const sort = one(sp.sort);
  if (sort) f = { ...f, sort: fromParams(sp).sort };
  const page = Math.min(400, Math.max(1, Number(one(sp.page)) || 1));
  const [board, res, top] = await Promise.all([read("board"), find(f, c.sport, c.law, 25, (page - 1) * 25), ask && page > 1 ? find(f, c.sport, c.law, 5) : null]);
  const said = ask ? ruleSay(parsed, f, top ? { ...top, total: top.total } : res, c.sport, c.law) : null;

  const href = (next: Find, extra: Record<string, string> = {}) => {
    const u = toParams(next);
    u.set("edited", "1");
    if (ask) u.set("ask", ask);
    for (const [k, v] of Object.entries(extra)) u.set(k, v);
    return `/coach/search?${u}`;
  };
  const without = (key: string): Find => {
    const n = { ...f };
    if (key === "moves") { delete n.moves_min; delete n.moves_max; } else if (key === "weight" || key === "height") { delete n[`${key}_min`]; delete n[`${key}_max`]; } else delete n[key as keyof Find];
    return n;
  };
  const moves = toParams(f).get("moves") ?? "";
  const confs = Array.from(new Set(teams.map((t) => t.conference).filter((x): x is string => !!x))).sort();
  const suggested = (ask || chips(f, c.sport, teams, parsed.likeName).map((x) => x.label).join(", ") || "My search").replace(/^./, (x) => x.toUpperCase());

  const count = `${res.more ? `${res.total} or more` : res.total.toLocaleString("en-US")} ${fresh ? `${c.sport} ` : ""}${res.total === 1 ? "player" : "players"}${f.status?.join() === "portal" ? early(c.sport) ? " reported for the portal" : " in the portal" : ""}`;

  return (
    <>
      <SearchBox ask={ask} examples={EXAMPLES[c.sport]} />
      {said ? <Answer first={said} ask={claudeConfigured() && said.picks.length && !f.who ? { question: ask, filters: edited ? toParams(f).toString() : "", world: "real" } : null} onBoard={board.items.map((i) => i.id)} /> : null}
      {parsed.instead && f.team === parsed.f.team ? <p className="muted">{parsed.instead.name} is read as the school. <Link href={href({ ...f, team: undefined, state: [parsed.instead.state] })} scroll={false}>Home state {parsed.instead.name} instead</Link></p> : null}
      {f.who && parsed.who?.other.length && parsed.who.how !== "last" ? <SwitchSport to={parsed.who.other[0].sport} text={res.total ? `There ${parsed.who.other.length === 1 ? "is one" : `are ${parsed.who.other.length}`} in ${parsed.who.other[0].sport} too.` : `You are looking at ${c.sport}.`} /> : f.who && parsed.who?.other.length && !res.total ? <SwitchSport to={parsed.who.other[0].sport} text={`You are looking at ${c.sport}.`} /> : null}
      <Tools chips={chips(f, c.sport, teams, parsed.likeName).map((x) => ({ label: x.label, href: href(without(x.key)) }))} save={!fresh && res.total ? <SaveSearch key={ask + toParams(f)} suggested={suggested.slice(0, 60)} ask={edited ? "" : ask} params={toParams(f).toString()} /> : null}>
        <form action="/coach/search" className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <input type="hidden" name="edited" value="1" />
          {ask ? <input type="hidden" name="ask" value={ask} /> : null}
          {(["who", "like", "days", "height_max", "weight_max"] as const).map((k) => (f[k] ? <input key={k} type="hidden" name={k} value={String(f[k])} /> : null))}
          {f.sort ? <input type="hidden" name="sort" value={f.sort} /> : null}
          <Select name="pos" label="Position" value={f.pos?.join(",") ?? ""} options={POSITIONS_REAL[c.sport].map((p) => [p, posName(p).replace(/^./, (x) => x.toUpperCase())])} />
          <Select name="status" label="Where he is" value={f.status?.join(",") ?? ""} options={[["portal", early(c.sport) ? REPORTED.badge : "In the portal"], ["rostered", "On a roster"], ["moved", "At a new school"]]} />
          <Select name="cls" label="Class" value={f.cls?.join(",") ?? ""} options={Object.entries(CLASS_NAME)} />
          <Select name="years" label="Years left, at least" value={f.years ? String(f.years) : ""} options={[["1", "1"], ["2", "2"], ["3", "3"], ["4", "4"]]} />
          <Select name="level" label="Level" value={f.level?.join(",") ?? ""} options={LEVELS[c.sport].map((l) => [l, l])} />
          <Select name="conference" label="Conference" value={f.conference ?? ""} options={confs.map((x) => [x, x])} />
          <Select name="team" label="School" value={f.team ?? ""} options={teams.map((t) => [t.id, t.name])} />
          <Select name="state" label="Home state" value={f.state?.join(",") ?? ""} options={Object.entries(STATE_NAMES).sort((a, b) => a[1].localeCompare(b[1]))} />
          <Select name="moves" label="Earlier moves" value={moves} options={[["never", "Never moved"], ["once", "Once"], ["twice", "Twice"], ["moved", "At least once"]]} />
          <label className="field">Weight, at least (pounds)<input key={`w${f.weight_min}`} name="weight_min" type="number" min={100} max={420} defaultValue={f.weight_min ?? ""} /></label>
          <label className="field">Height, at least (inches)<input key={`h${f.height_min}`} name="height_min" type="number" min={60} max={90} defaultValue={f.height_min ?? ""} /></label>
          <Select name="starts" label={c.sport === "football" ? "Games started in 2025, at least" : "Games started, at least"} value={f.starts ? String(f.starts) : f.started ? "1" : ""} options={[["1", "1"], ["3", "3"], ["6", "6"], ["10", "10"]]} />
          <div className="col-span-2 flex flex-wrap gap-2 md:col-span-4"><button className="btn">Show players</button><Link href="/coach/search" className="btn-quiet inline-flex items-center">Start over</Link></div>
        </form>
      </Tools>
      {res.rows.length || !said ? <section className="card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2>{count}</h2>
          <Seg label="Sort" items={[["best", "Best"], ["newest", "Newest"], ["heaviest", "Heaviest"], ["tallest", "Tallest"], ["name", "Name"]].map(([k, label]) => ({ on: (f.sort ?? "best") === k, label, href: href({ ...f, sort: k === "best" ? undefined : (k as Find["sort"]) }) }))} />
        </div>
        <p className="muted mt-1 !max-w-none">{f.sort ? "" : "Best means most starts and games played. "}Open a player to see who says each fact, and since when.{!said && early(c.sport) && f.status?.join() === "portal" ? ` ${REPORTED.note}` : ""}</p>
        {res.rows.length ? <ul className="mt-2">{res.rows.map((r) => <Row key={r.id} c={r} law={c.law} starts={res.starts[r.id]} was={res.was[r.id]} />)}</ul> : <div className="mt-3"><Empty title="No players on this page">Remove a filter above, or <Link href="/coach/search">start over</Link>.</Empty></div>}
        <Pager page={page} total={res.total} size={25} href={(n) => href(f, { page: String(n) })} />
      </section> : null}
    </>
  );
}
