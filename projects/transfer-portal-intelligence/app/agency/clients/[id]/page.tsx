import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Confirmations, PortalBadge } from "@/components/agency/ClientList";
import { Card, Empty, Head, SampleTag } from "@/components/kit/ui";
import { Mark } from "@/components/kit/fact";
import { CLASS_WORD, CLOSED, confirmed, enteredPortal, forUs, fullName, isOurs, linkState, on, PROGRAM, roster, school, STALE_DAYS, threads, waitsFor } from "@/lib/agency";
import { statText } from "@/lib/domain";
import { POS_WORD } from "@/lib/gm";
import { fixes } from "@/lib/me";
import { HERO, MY_AGENCY, priv } from "@/lib/priv";
import { athleteCard } from "@/lib/queries";
import { read } from "@/lib/store";
import { ctx, sampleSport } from "@/lib/ui";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const [c, { id }] = await Promise.all([ctx(), params]);
  const [r, t, me, flags] = await Promise.all([roster(c), threads(c), read("me"), read("flags")]);
  const claim = r.claims[id] && forUs(r.claims[id]);
  const a = /^a\d+$/.test(id) && isOurs(claim) ? await athleteCard(c.vid, c.day, id) : null;
  if (!a || a.sport !== sampleSport(c.sport)) return (
    <Empty title="He is not on your list in this sport"><Link href="/agency">Go to My clients</Link>, where you can claim him by name.</Empty>
  );
  const mine = me[id], s = linkState(claim, c.day), p = priv(a), thread = t.items.find((x) => x.athleteId === id), entered = enteredPortal(a, mine);
  // Public rosters name basketball positions as guard, forward or center.
  const at = c.sport === "basketball" ? ({ PG: "G", SG: "G", SF: "F", PF: "F" }[a.position] ?? a.position) : a.position;
  const atWord = ({ G: "guard", F: "forward", C: "center", OL: "offensive lineman", DL: "defensive lineman" } as Record<string, string>)[at] ?? POS_WORD[a.position];
  const film = (mine?.film?.length ? mine.film : p.film).filter((f) => f.shown);
  const seen = (HERO.football === id || HERO.basketball === id ? !!mine?.claimed : a.status !== "rostered") ? film : [];
  const wants = mine?.wants?.length ? mine.wants : p.wants;
  const hero = id === HERO.football || id === HERO.basketball, asked = (claim.agencyDay ?? 0) >= 1 && (claim.playerDay ?? -999) < claim.agencyDay!;
  const fix = fixes(flags.items, id);
  const facts = [["Height", `${Math.floor(a.height / 12)}'${a.height % 12}"`, "height"], ["Weight", `${a.weight} lb`, "weight"], ["Last season", statText(a.stat_value, a.stat_label), "stat"], ["Seasons left", String(a.elig_left), "left"], ["Home town", a.home_town.includes(",") ? a.home_town : `${a.home_town}, ${a.home_state}`, "home_town"]] as const;
  const line = s === "disputed" ? `${claim.disputedBy} says it speaks for him too. Only he can settle it.`
    : s === "waiting" ? (asked ? "You asked him. Programs see no agency for him until he says yes." : "He has not said yet that you speak for him.")
    : s === "stale" ? `He last confirmed ${c.day - claim.playerDay!} days ago. After ${STALE_DAYS} days programs stop trusting it.`
    : s === "refused" ? claim.disputedBy ? `He chose ${claim.disputedBy} on ${on(claim.playerDay!)}. Programs see their name, not yours.` : "He says you do not speak for him. Programs no longer see your name with him."
    : `He confirmed you himself on ${on(claim.playerDay!)}. That is what a program sees.`;
  const last = thread?.messages.at(-1);
  return (
    <div className="stack">
      <Head title={fullName(a)} lead={`${CLASS_WORD[a.cls] ?? a.cls} ${POS_WORD[a.position] ?? a.position} at ${school(a)}`}><SampleTag /><PortalBadge a={a} me={mine} /><Link className="btn2 btn-sm" href="/agency">All clients</Link></Head>
      <Card>
        <div className="grid items-center gap-x-10 gap-y-5 lg:grid-cols-2">
          <div>
            <h2 className="!text-[24px]">{s === "disputed" ? "Two agencies claim him" : confirmed(s) && s !== "stale" ? "You speak for him" : s === "refused" ? "He said no" : "Do you speak for him?"}</h2>
            <p className="mt-1.5 text-[16px]">{line}</p>
            {s === "disputed" || s === "waiting" || s === "stale" ? <div className="mt-4 flex flex-wrap items-center gap-3">{asked ? <><span className="muted">Asked on {on(claim.agencyDay!)}.</span>{hero ? <Link className="btn2" href="/player/agent">Answer as the player</Link> : <span className="muted">Players usually answer by the next day.</span>}</> : <Act op="claim.ask" input={{ id }} label={s === "disputed" ? "Ask him to settle it" : "Ask him"} className="btn" />}</div> : null}
          </div>
          <Confirmations claim={claim} today={c.day} big />
        </div>
      </Card>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,.9fr)]">
        <Card title="What a program sees">
          <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
            {facts.map(([l, v, k]) => <div key={k}><dt className="flex items-center gap-1.5 text-[13px] text-muted"><Mark by={fix[k] ? "player" : "school"} size={13} />{l}</dt><dd className="font-display text-[18px] font-bold leading-tight">{fix[k]?.to ?? v}</dd></div>)}
          </dl>
          <ul className="mt-5 border-t border-line pt-2 text-[14.5px]">
            {([["Film", seen.length ? seen.map((f) => f.title).join(", ") : "None shown"], ["Agent", confirmed(s) ? `${MY_AGENCY}, confirmed by him` : s === "refused" && claim.disputedBy ? `${claim.disputedBy}, confirmed by him` : "None, until he has answered"], ["In the portal", entered ? "Yes" : "Nothing about whether he may leave"]] as const).map(([l, v]) => <li key={l} className="rowline grid grid-cols-[110px_minmax(0,1fr)] gap-3 py-2"><span className="text-muted">{l}</span><b>{v}</b></li>)}
          </ul>
        </Card>
        <div className="stack">
          <Card title="Who could need him">
            {confirmed(s) ? <p className="mb-3 text-[15px]">He is looking for: <b>{wants.join(", ").toLowerCase()}</b>. Only you see this.</p> : <p className="mb-3 text-[15px]">Public rosters show which teams are likely to be short at his position.</p>}
            <Link className="btn2" href={`/agency/needs?pos=${at}`}>See teams short of a {atWord}</Link>
          </Card>
          <Card title={`Talk with ${PROGRAM}`}>
            {!entered ? <p>{CLOSED}</p> : thread ? (
              <>
                {last ? <blockquote className="rounded-lg bg-soft px-3.5 py-2.5"><p>{last.text}</p><p className="muted mt-1">{last.from === "agency" ? "You" : last.from === "player" ? "He" : "They"} wrote on {on(last.day)}</p></blockquote> : <p className="muted">Nothing written yet.</p>}
                <Link className={`${waitsFor(thread, "agency") ? "btn" : "btn2"} mt-3`} href={`/agency/messages?t=${thread.id}`}>{waitsFor(thread, "agency") ? "Answer them" : "Open the conversation"}</Link>
              </>
            ) : <Act op="thread.start" input={{ id }} label={`Write to ${PROGRAM} about him`} then={`/agency/messages?t=th-${id}`} className="btn2" />}
          </Card>
        </div>
      </div>
    </div>
  );
}
