import Link from "@/components/Link";
import { notFound } from "next/navigation";
import { read } from "@/lib/store";
import { CYCLE, feet, moveups, realPlayer, stat, type FactSrc } from "@/lib/real";
import { clockFact, LAW, quietSeasons, RULE_TEXT, REPORTED, REPORTED_BEFORE_WINDOW, startedIn2022, transferFact, WINDOWS } from "@/lib/law";
import { teamHref, type Ctx } from "@/lib/ui";
import { Fact, Legend, Mark, SRC, day } from "../kit/fact";
import { Badge, Card, Pos } from "../kit/ui";
import { AddToBoard, LawSwitch, WrongFact } from "./parts";
import { NameLine } from "./NameLine";
import { StatusTrack } from "./StatusTrack";

const CLS: Record<string, string> = { FR: "Freshman", SO: "Sophomore", JR: "Junior", SR: "Senior", GR: "Graduate" };

export const POS_NAME: Record<string, string> = { QB: "Quarterback", RB: "Running back", FB: "Fullback", WR: "Wide receiver", TE: "Tight end", OL: "Offensive line", OT: "Offensive tackle", OG: "Offensive guard", DL: "Defensive line", DE: "Defensive end", DT: "Defensive tackle", NT: "Nose tackle", EDGE: "Edge rusher", LB: "Linebacker", CB: "Cornerback", DB: "Defensive back", S: "Safety", K: "Kicker", PK: "Kicker", P: "Punter", LS: "Long snapper", G: "Guard", F: "Forward", C: "Center", PG: "Point guard", SG: "Shooting guard", SF: "Small forward", PF: "Power forward" };

export async function RealPlayer({ id, c }: { id: string; c: Ctx }) {
  const [d, board, flags, ups] = await Promise.all([realPlayer(id), read("board"), read("flags"), moveups(id.startsWith("mb:") ? "basketball" : "football")]);
  if (!d) notFound();
  const { p, team, seasons, portal } = d;
  const src = (k: string): FactSrc | undefined => p.facts?.[k];
  const from = (k: string) => { const s = src(k); return { by: SRC[s?.src ?? "calc"].by, who: SRC[s?.src ?? "calc"].label, on: s?.as_of ?? null }; };
  const also = (k: string) => { const a = src(k)?.also; return a && a.v !== "" ? `${SRC[a.src]?.label ?? "Another source"} says ${k === "height" ? feet(Number(a.v)) : k === "weight" ? `${a.v} lb` : a.v}. We show the ${SRC[src(k)!.src].label.split(",")[0]} value.` : undefined; };
  const tf = transferFact(p.moves, c.law, p.cls), cf = clockFact(p.clock_left, p.cls, c.law, p.sport, quietSeasons(p.sport, seasons));
  const now = portal.find((x) => x.cycle === CYCLE[p.sport]) ?? null;
  const signed = c.law === "signed", early = REPORTED_BEFORE_WINDOW(p.sport, p.status_date);
  const own2022 = startedIn2022(seasons.map((s) => s.label));
  const place = Number(String(p.stat_of ?? "").split(" of ")[0]), of = Number(String(p.stat_of ?? "").split(" of ")[1]);
  const oln = p.pos === "OL" ? "The source says offensive line. It doesn't say left or right tackle: check that on film." : undefined;
  const newest = seasons[0], started = seasons.find((s) => s.gs != null && s.gs > 0);
  const at = started?.team_name && started.team_name !== team?.name ? ` at ${started.team_name}` : "";
  const played = p.gs ? `${p.gs} starts in ${newest?.label}` : p.gp && p.gs === 0 ? `${p.gp} games in ${newest?.label}, no start` : started ? `${started.gs} starts in ${started.label}${at}` : p.gp ? `${p.gp} games in ${newest?.label}` : "";
  const reasons = [played, p.weight ? `${p.weight} lb` : "", signed && tf.value === "Not used" ? "free transfer not used" : ""].filter(Boolean);
  const why = reasons.length ? reasons.join(", ") : `${p.pos ?? "Player"} from ${team?.name ?? "the portal"}`;
  const up = ups.filter((u) => u.pos === p.pos && u.from_level === team?.level && u.n >= 10 && u.to_level !== u.from_level)[0];
  const mine = flags.items.filter((f) => f.athleteId === id);
  return (
    <div className="stack">
      <NameLine name={p.name} rest={[team?.name, p.pos ? POS_NAME[p.pos] ?? p.pos : ""].filter(Boolean).join(", ")} />
      <header className="card !p-0">
        <div className="h-2 rounded-t-lg" style={{ background: team?.color ?? "#0b2a20" }} />
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3 p-4 md:p-6">
          <span className="flex h-[74px] w-[74px] items-center justify-center rounded-lg bg-accent font-display text-[28px] font-extrabold text-white" style={{ fontStretch: "88%" }}>{p.pos ?? "?"}</span>
          <div className="min-w-0 flex-1 basis-[260px]">
            <h1>{p.name}</h1>
            <p className="mt-1.5 text-[16px] text-[#33443b]">{team ? <Link href={teamHref(team.id)}>{team.name}</Link> : null}{team?.conference ? `, ${team.conference}` : ""}{p.cls ? `. ${CLS[p.cls] ?? p.cls}` : ""}{p.jersey ? `, number ${p.jersey}` : ""}</p>
          </div>
          <div className="flex flex-col items-start gap-1.5 md:items-end">
            <Badge kind={p.status === "portal" ? "portal" : p.status === "moved" ? "committed" : "rostered"}>{p.status === "portal" ? early ? REPORTED.none : "In the portal, no new school recorded" : p.status === "moved" ? `Moved${p.dest_name ? ` to ${p.dest_name}` : " to his present team"}` : "On the roster, not in the portal"}</Badge>
            <span className="text-[13px] text-muted">{p.status_date ? `Since ${day(p.status_date)}. ` : ""}Last looked {day(now?.as_of ?? team?.as_of)} <Mark by="school" size={13} /></span>
          </div>
        </div>
        {p.status !== "rostered" ? <StatusTrack steps={[
          { q: "Reported", a: p.status_date ? day(p.status_date) : "Not in our sources", by: p.status_date ? "school" : "unknown", who: p.status_date ? SRC[p.status_src ?? "cfbd"]?.label : undefined },
          { q: "His school filed it", a: early && !own2022 ? `Not before ${day(WINDOWS.football.open)}` : "Nobody has said", by: "unknown", who: early && !own2022 ? "The window is not open yet" : "The NCAA file is not public" },
          { q: "He picked a school", a: p.dest_name ?? (p.status === "moved" ? team?.name : null) ?? "None recorded", by: p.dest_name || p.status === "moved" ? "school" : "unknown", who: p.dest_name || p.status === "moved" ? undefined : `Last looked ${day(now?.as_of ?? team?.as_of)}` },
          { q: "He enrolled", a: p.status === "moved" && !early ? `On the ${seasons[0]?.label ?? ""} roster` : "Nobody has said", by: p.status === "moved" && !early ? "school" : "unknown" },
        ]} /> : null}
      </header>

      <section data-tour="law-box" className={`rounded-lg border-2 p-4 transition-colors md:p-6 ${signed ? "border-flag bg-flagsoft" : "border-line bg-card"}`} aria-label="Can he play next season?">
        <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="!text-[22px]">If he moves now</h2><LawSwitch law={c.law} /></div>
        <div className="mt-4 grid gap-5 md:grid-cols-2">
          <div data-tour="transfer" className="p-1">
            <span className="label">{signed ? "Free transfer" : "Limit on transfers"}</span>
            <div className={`mt-0.5 font-display text-[30px] font-extrabold leading-none ${tf.tone === "good" ? "text-pine" : tf.tone === "unknown" ? "text-unknown" : "text-deep"}`} style={{ fontStretch: "108%" }}>{tf.value}</div>
            <p className="mt-2 text-[15px]">{tf.note}</p>
            <p className="mt-1.5 text-[13px] text-muted"><Mark by="calc" size={13} /> Moves counted from rosters, {seasons.length ? `${seasons[seasons.length - 1].label} to ${seasons[0].label}` : "all seasons we have"}{signed ? <>. Rule: <a href={LAW.rules[0].url}>{LAW.rules[0].source}</a></> : null}</p>
          </div>
          <div data-tour="clock-fact" className="p-1">
            <span className="label">{signed ? "Years left on the clock" : "Seasons left"}</span>
            <div className={`mt-0.5 font-display text-[30px] font-extrabold leading-none ${cf.tone === "unknown" ? "text-unknown" : cf.tone === "warn" ? "text-warn" : "text-deep"}`} style={{ fontStretch: "108%" }}>{cf.value}</div>
            <p className="mt-2 text-[15px]">{cf.note}</p>
            <p className="mt-1.5 text-[13px] text-muted"><Mark by="calc" size={13} /> {signed ? <>Rule: <a href={LAW.rules[1].url}>{LAW.rules[1].source}</a></> : "Worked out by us, not a ruling"}</p>
          </div>
        </div>
        <details className="mt-3 text-[14px]"><summary className="cursor-pointer font-semibold">{signed ? "What the new law says" : "What today's rules say"}</summary><ul className="mt-1.5 list-disc pl-5">{RULE_TEXT(c.law).map((r) => <li key={r.key} className="mt-1">{r.text} {signed ? <a href={r.url}>{r.source}</a> : null}</li>)}</ul></details>
        <p className="mt-3 !max-w-none border-t border-black/10 pt-3 text-[13.5px] text-muted">{signed ? "Shown as if the law were signed. " : ""}{LAW.name}: {LAW.statusLine} His school&apos;s compliance office has the last word.</p>
      </section>

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.12fr)_minmax(0,.88fr)]">
        <div className="stack">
          <Card title="What we know" aside="who says so, since when" tour="facts">
            <Fact label="Position" value={(p.pos && POS_NAME[p.pos_raw ?? ""]) || POS_NAME[p.pos ?? ""] || p.pos_raw} {...from("pos")} note={oln} />
            <Fact label="Height" value={feet(p.height)} {...from("height")} note={also("height")} />
            <Fact label="Weight" value={p.weight ? `${p.weight} lb` : null} {...from("weight")} note={also("weight")} />
            <Fact label="Class" value={p.cls ? CLS[p.cls] ?? p.cls : null} {...from("cls")} />
            <Fact label="Home town" value={[p.home_city, p.home_state].filter(Boolean).join(", ")} {...from("home_city")} />
            <Fact label="High school" value={p.high_school} {...from("high_school")} />
            <Fact label={p.stat_label ? p.stat_label[0].toUpperCase() + p.stat_label.slice(1) + (p.sport === "football" && !/ in 20/.test(p.stat_label) ? " in 2026" : "") : "Main number"} value={stat(p) ? Number(p.stat_value).toLocaleString("en-US", { maximumFractionDigits: 1 }) : null} {...from("stat_value")} note={[place && of && place / of <= 0.2 ? `Number ${place} of ${of} at his position and level.` : "", p.sport === "football" && /started in 2025/.test(p.stat_label ?? "") ? `${at ? `Played${at}. ` : ""}2026 starts are not in our source.` : ""].filter(Boolean).join(" ") || undefined} />
            <Fact label="Agent, health, classes, pay" value={<span className="text-muted">Not shown</span>} by="unknown" who="Only the player can share these. Open an invented player to see how that looks" />
            <div className="mt-3"><Legend /></div>
            <div className="mt-3 border-t border-line pt-3">
              <WrongFact id={id} name={p.name} by="coach" fields={[{ field: "Weight", now: p.weight ? `${p.weight} lb` : "unknown" }, { field: "Height", now: feet(p.height) ?? "unknown" }, { field: "Position", now: p.pos_raw ?? p.pos ?? "unknown" }, { field: "Class", now: p.cls ?? "unknown" }, { field: "Home town", now: p.home_city ?? "unknown" }]} />
              {mine.map((f) => <p key={f.id} className="mt-2 text-[13.5px]"><Badge kind="portal">Reported</Badge> {f.field}: {f.from}, should be {f.to}. The page keeps the source&apos;s value until a person has checked it.</p>)}
            </div>
          </Card>
        </div>
        <div className="stack">
          <Card title="Our board" tour="board"><AddToBoard id={id} name={p.name} pos={p.pos ?? ""} on={board.items.some((x) => x.id === id)} reasons={[why]} /></Card>
          <Card title="His path" aside={<><Mark by="school" size={13} /> rosters and portal entries</>}>
            <ol className="flex flex-col">
              {seasons.map((s, i) => {
                // An entry stands at the school he left: cycle 2026 follows the 2025 football season and the 2025-26 basketball season.
                const e = portal.find((x) => x.cycle === (p.sport === "football" ? s.season + 1 : s.season) && x.origin_team_id === s.team_id);
                return (
                  <li key={`${s.season}${s.team_id}`} className="relative border-l-2 border-line pb-4 pl-4 last:pb-0">
                    <span className={`absolute -left-[7px] top-[6px] h-3 w-3 rounded-full ${seasons[i + 1] && seasons[i + 1].team_id !== s.team_id ? "bg-flag" : "bg-pine"}`} />
                    <div className="flex items-baseline justify-between gap-3"><b>{s.team_name}</b><span className="num text-[14px] text-muted">{s.label}</span></div>
                    <div className="text-[14px] text-muted">{[s.cls ? CLS[s.cls] ?? s.cls : null, s.gs != null ? `${s.gs} ${s.gs === 1 ? "start" : "starts"}` : null, s.gp != null ? `${s.gp} ${s.gp === 1 ? "game" : "games"}` : null].filter(Boolean).join(", ") || "Games not in the source"}{e?.entered ? `. ${REPORTED_BEFORE_WINDOW(p.sport, e.entered) ? "Reported for the portal" : "Portal entry reported"} ${day(e.entered)}` : ""}</div>
                    {(s.stats ?? []).some((x) => !["gp", "gs"].includes(x.k)) ? <div className="mt-0.5 text-[14px]">{s.stats!.filter((x) => !["gp", "gs"].includes(x.k)).slice(0, 4).map((x) => `${typeof x.v === "number" ? x.v.toLocaleString("en-US", { maximumFractionDigits: 1 }) : x.v} ${x.label}`).join(", ")}</div> : null}
                  </li>
                );
              })}
            </ol>
            {p.status === "portal" && now ? <p className="mt-3 rounded-md bg-flagsoft px-3 py-2 text-[14px]">Reported {day(now.entered)} by {SRC[now.src]?.label ?? now.src}. {early && !own2022 ? "The window opens January 4, so this says that he will enter, not that his school has filed it. " : ""}&quot;No new school recorded&quot; is not the same as &quot;no school&quot;.</p> : null}
          </Card>
          {up ? <Card title={`From ${up.from_level} to ${up.to_level}`} aside={<Badge kind="calc">Worked out</Badge>}><p className="text-[15px]">{up.plain}</p><p className="mt-1.5 text-[13.5px] text-muted">Players at {POS_NAME[up.pos]?.toLowerCase() ?? up.pos}, {up.years}. A group, not a forecast for him. <Link href="/coach/moving-up">See all groups</Link></p></Card> : null}
          <Card title="Contact"><p className="text-[15px]">{early ? `${own2022 ? "" : "The window opens January 4. "}Nobody calls before his school has filed the entry.` : p.status === "portal" ? "He is reported in the portal. Check the NCAA file before anyone calls." : `He is not in the portal.${own2022 ? "" : ` The next window is ${WINDOWS[p.sport].text}.`}`}</p><p className="mt-1.5 text-[13.5px] text-muted">We show the facts and the time we looked. The school decides whether to call.</p></Card>
        </div>
      </div>
    </div>
  );
}
