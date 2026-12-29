/** The page a coach gets for an invented player: the same build as Real.tsx, plus what only invented players have. */
import Link from "@/components/Link";
import { notFound } from "next/navigation";
import { Fact, Legend, Mark, day } from "../kit/fact";
import { Confirmations } from "../agency/ClientList";
import { Rows } from "../me/bits";
import { Badge, Card, SampleTag } from "../kit/ui";
import { AddToBoard, LawSwitch, WrongFact } from "./parts";
import { dayDate, entryDate, statText } from "@/lib/domain";
import { CHECKED, claimFor, CLASS_NAME, fixes, meOf, on, POSITION, viewOf } from "@/lib/me";
import { clockFact, LAW, RULE_TEXT, transferFact, WINDOWS } from "@/lib/law";
import { HERO, priv } from "@/lib/priv";
import { profile } from "@/lib/queries";
import { read } from "@/lib/store";
import type { Ctx } from "@/lib/ui";

export async function SamplePlayer({ id, c }: { id: string; c: Ctx }) {
  const [d, board, flags, mine] = await Promise.all([profile(c.vid, c.day, id), read("board"), read("flags"), read("me")]);
  if (!d) notFound();
  const a = d.card, p = priv(a), sport = a.sport === "Basketball" ? "basketball" : "football";
  const isHero = id === HERO.football || id === HERO.basketball;
  const me = meOf(mine[id], a);
  // Only the two players of the story have settings of their own; the others show what their status allows.
  if (!isHero) { me.claimed = a.status !== "rostered"; me.entered = a.status !== "rostered"; me.enteredDay = a.entry_day ?? a.commit_day ?? 1; }
  const claim = await claimFor(c, a);
  const view = viewOf("other", a, me, claim, flags.items), got = (k: string) => view.find((r) => r.key === k)?.value ?? null;
  const fx = fixes(flags.items, id), mineFlags = flags.items.filter((f) => f.athleteId === id);
  const inPortal = a.status === "portal" || (isHero && me.entered && a.status === "rostered");
  const moved = a.status === "committed";
  // origin_name is the school he is leaving, so only a finished move counts as one.
  const moves = moved && a.origin_name ? 1 : 0, juco = a.juco_school ? `He started at ${a.juco_school}, a junior college, which uses up nothing.` : "";
  const signed = c.law === "signed";
  const rule = transferFact(moves, c.law, a.cls, moves > 0);
  const tf = moves ? rule : { ...rule, note: signed && rule.tone === "good" ? `No earlier move between four-year schools. Enrolling at a new school now uses it. ${juco}` : `${rule.note.replace("No move seen on a roster", "No earlier move between four-year schools")} ${juco}` };
  const clock = clockFact(a.elig_left, a.cls, c.law), cf = { ...clock, note: clock.note.replace(`(${a.cls})`, `(${(CLASS_NAME[a.cls] ?? a.cls).toLowerCase()})`) };
  const name = `${a.first} ${a.last}`;
  const facts = d.fields.filter((f) => f.field !== "Agent" && !(f.field === "Previous school" && (!f.platform || f.platform === a.cur_name)));
  const clips = me.claimed ? me.film.filter((f) => f.shown) : [];
  const stories = ([["coach", "What a coach should know"], ["why", "Why he is moving on"], ["looking", "What he is looking for"]] as const).map(([k, t]) => ({ t, v: got(k) })).filter((x) => x.v);
  const why = [d.stats[0] ? `${statText(d.stats[0].stat_value, d.stats[0].stat_label)} in ${d.stats[0].season}` : "", fx.weight?.to ?? `${a.weight} lb`].filter(Boolean).join(", ");
  const said = (x: { sources: { feed: string; day: number; value: string }[] }) => x.sources[0];
  const link = claim && (!isHero || claim.answer === "confirmed") ? claim : null;
  const shared = [clips.length || stories.length ? "" : "film or a word of his own", link ? "" : "an agent", got("classes") ? "" : "his classes", !isHero && inPortal ? "" : "his health"].filter(Boolean);
  return (
    <div className="stack">
      <header className="card !p-0">
        <div className="h-2 rounded-t-lg bg-deep" />
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3 p-4 md:p-6">
          <span className="flex h-[74px] w-[74px] items-center justify-center rounded-lg bg-accent font-display text-[28px] font-extrabold text-white" style={{ fontStretch: "88%" }}>{a.position}</span>
          <div className="min-w-0 flex-1 basis-[260px]">
            <h1>{name}</h1>
            <p className="mt-1.5 text-[16px] text-[#33443b]">{a.cur_name ?? a.origin_name ?? a.juco_school}. {CLASS_NAME[a.cls] ?? a.cls}</p>
          </div>
          <div className="flex flex-col items-start gap-1.5 md:items-end">
            <span className="flex flex-wrap gap-2"><SampleTag /><Badge kind={inPortal ? "portal" : moved ? "committed" : "rostered"}>{inPortal ? "In the portal" : moved ? `Committed to ${a.cur_name}` : "On the roster, not in the portal"}</Badge></span>
            <span className="text-[13px] text-muted">{isHero && me.entered ? `Since ${on(me.enteredDay ?? 1)}. ` : ""}Last looked {on(c.day)} <Mark by="school" size={13} /></span>
          </div>
        </div>
      </header>

      <section className={`rounded-lg border-2 p-4 transition-colors md:p-6 ${signed ? "border-flag bg-flagsoft" : "border-line bg-card"}`} aria-label="Can he play next season?">
        <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="!text-[22px]">If he moves now</h2><LawSwitch law={c.law} /></div>
        <div className="mt-4 grid gap-5 md:grid-cols-2">
          {([["transfer", signed ? "Free transfer" : "Limit on transfers", tf, LAW.rules[0]], ["clock-fact", signed ? "Years left on the clock" : "Seasons left", cf, LAW.rules[1]]] as const).map(([tour, label, f, rule]) => (
            <div key={tour} data-tour={tour} className="p-1">
              <span className="label">{label}</span>
              <p className={`font-display text-[30px] font-extrabold leading-tight ${f.tone === "good" ? "text-pine" : f.tone === "warn" ? "text-warn" : f.tone === "unknown" ? "text-unknown" : "text-ink"}`}>{f.value}</p>
              <p className="mt-1 text-[14px] text-muted">{f.note}</p>
              <p className="mt-1.5 text-[13px]"><a href={rule.url}>{rule.source}</a></p>
            </div>
          ))}
        </div>
        <details className="mt-3 text-[14px]"><summary className="cursor-pointer font-semibold">{signed ? "What the new law says" : "What today's rules say"}</summary><ul className="mt-1.5 list-disc pl-5">{RULE_TEXT(c.law).map((r) => <li key={r.key} className="mt-1">{r.text} {signed ? <a href={r.url}>{r.source}</a> : null}</li>)}</ul></details>
        <p className="mt-3 text-[13.5px] text-muted">{LAW.statusLine} The school decides who may play.</p>
      </section>

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.12fr)_minmax(0,.88fr)]">
        <div className="stack">
          <Card title="What we know" aside="who says so, since when" tour="facts">
            {facts.map((f) => {
              const k = f.field.toLowerCase().replace(/ /g, "_"), fixed = fx[k], s = said(f);
              const value = fixed?.to ?? (k === "position" ? POSITION[f.platform] ?? f.platform : k === "class" ? CLASS_NAME[f.platform] ?? f.platform : f.platform);
              return (
                <Fact key={f.field} label={f.field} value={value} by={fixed ? "player" : "school"} who={fixed ? CHECKED : s?.feed} on={dayDate(fixed?.day ?? s?.day ?? 1)}>
                  {f.sources.length > 1 ? (
                    <details className="mt-1 text-[13.5px] text-muted"><summary className="cursor-pointer">{f.conflict ? "Sources disagree. See all" : `${f.sources.length} sources`}</summary>
                      <ul className="mt-1">{f.sources.map((x, i) => <li key={i}>{x.feed}, {on(/portal/i.test(x.feed) ? Math.max(0, x.day) : x.day)}: {x.value}</li>)}</ul>
                    </details>
                  ) : null}
                </Fact>
              );
            })}
            <Legend className="mt-3" />
            <div className="mt-3">
              <WrongFact id={id} name={name} by="coach" fields={facts.map((f) => ({ field: f.field, now: fx[f.field.toLowerCase().replace(/ /g, "_")]?.to ?? f.platform }))} />
              {mineFlags.filter((f) => f.status === "open").map((f) => <p key={f.id} className="mt-2 text-[13.5px]"><Badge kind="portal">Reported</Badge> {f.field}: {f.from}, should be {f.to}. The page keeps the old value until a person has checked it.</p>)}
            </div>
          </Card>
          {clips.length || stories.length ? (
            <Card title="From him" aside={<span className="inline-flex items-center gap-1.5"><Mark by="player" size={13} />his own words and film</span>}>
              {clips.length ? <ol className="flex flex-wrap gap-3">{clips.map((f, i) => <li key={`${i}${f.title}`} className="flex min-w-[200px] flex-1 items-center gap-3 rounded-lg bg-soft p-2.5"><span aria-hidden className="flex h-[46px] w-[72px] shrink-0 items-center justify-center rounded-md bg-deep text-white"><svg width="20" height="20" viewBox="0 0 22 22"><path d="M6 3.5v15l12.5-7.5z" fill="currentColor" /></svg></span><span className="leading-snug"><b className="block">{f.url ? <a href={f.url} rel="noreferrer noopener" target="_blank">{f.title}</a> : f.title}</b><span className="text-[13px] text-muted">{f.season} season</span></span></li>)}</ol> : null}
              {stories.map((x) => <div key={x.t} className="rowline mt-3 pb-3"><h3>{x.t}</h3><p className="mt-0.5 break-words text-[16px]">{x.v}</p></div>)}
            </Card>
          ) : null}
        </div>
        <div className="stack">
          <Card title="Our board" tour="board"><AddToBoard id={id} name={name} pos={a.position} on={board.items.some((x) => x.id === id)} reasons={[why]} /></Card>
          <Card title="Who speaks for him">
            {link ? (
              <>
                <p className="mb-3 text-[16px]">{link.answer === "refused" ? <>He says that <b>{link.agency}</b> does not speak for him.</> : link.answer === "confirmed" ? <><b>{link.agency}</b>. He said so himself on {on(link.playerDay ?? 1)}.</> : link.disputedBy ? <><b>{link.agency}</b> and <b>{link.disputedBy}</b> both say they do. He has not settled it.</> : <><b>{link.agency}</b> says so. He has not confirmed it.</>}</p>
                {link.agencyDay != null ? <Confirmations claim={link} today={c.day} /> : null}
              </>
            ) : <p>{isHero ? "He has not named anybody." : "No agent on file."}</p>}
            <p className="mt-4 border-t border-line pt-3">{inPortal ? <Link className="btn2" href={`/coach/messages?player=${id}`}>Send a message</Link> : <span className="muted">{moved ? "He has committed, so there is nothing to send." : `He is not in the portal, so you may not contact him. The window is ${WINDOWS[sport].text}.`}</span>}</p>
          </Card>
          {inPortal || got("classes") ? (
            <Card title="Health and classes" aside="shared by him">
              <Rows empty="Not shared" rows={[
                { key: "health", label: "Health", value: !isHero && inPortal ? p.injury?.text ?? "Nothing reported" : null, by: "school", who: `From the school${p.injury ? `, ${day(p.injury.since)}` : ""}` },
                { key: "classes", label: "Classes", value: got("classes"), by: "player" },
              ]} />
            </Card>
          ) : null}
          <Card title="His path">
            <ol className="flex flex-col">
              {[...d.stats.map((s) => ({ key: `s${s.season}`, t: `${c.sport === "basketball" ? `${s.season}-${(s.season + 1) % 100}` : s.season} season`, sub: `${statText(s.stat_value, s.stat_label)}, ${s.games} games` })), ...d.timeline.map((t, i) => ({ key: `t${i}`, t: t.text, sub: day(entryDate(t.day)) })), ...(isHero && me.entered ? [{ key: "entered", t: `Told ${a.cur_name} he will enter the portal`, sub: on(me.enteredDay ?? 1) }] : [])].map((x) => (
                <li key={x.key} className="relative border-l-2 border-line pb-3 pl-4 last:pb-0"><span className="absolute -left-[7px] top-[6px] h-3 w-3 rounded-full bg-pine" /><b>{x.t}</b><div className="text-[14px] text-muted">{x.sub}</div></li>
              ))}
            </ol>
            <p className="muted mt-2">High school: {d.hs_school}{d.redshirt ? ". He has sat out one season" : ""}.</p>
          </Card>
        </div>
      </div>
      {shared.length && !inPortal ? <p className="muted !max-w-none">Not on this page, because he has not shared it: {shared.length > 1 ? `${shared.slice(0, -1).join(", ")} and ${shared.at(-1)}` : shared[0]}.</p> : null}
    </div>
  );
}
