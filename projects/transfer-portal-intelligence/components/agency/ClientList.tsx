import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Badge, Card, Pos } from "@/components/kit/ui";
import { confirmed, enteredPortal, fullName, linkState, on, PROGRAM, school, STALE_DAYS, STATE_TEXT, waitsFor, type LinkState } from "@/lib/agency";
import { HERO } from "@/lib/priv";
import type { AthleteCard } from "@/lib/queries";
import type { Claim, Me, Thread } from "@/lib/store";

export const PortalBadge = ({ a, me }: { a: AthleteCard; me?: Me }) =>
  a.status === "committed" ? <Badge kind="committed">Committed to a new school</Badge> : enteredPortal(a, me) ? <Badge kind="portal">In the portal</Badge> : <Badge kind="rostered">On the roster</Badge>;
export const StateBadge = ({ s }: { s: LinkState }) => <Badge kind={s === "disputed" || s === "refused" ? "hold" : s === "all" || s === "player" ? "committed" : "portal"}>{STATE_TEXT[s]}</Badge>;

/** The three who can confirm that this agency speaks for him, as three marks on one line. */
export function Confirmations({ claim, today, big = false, you = false }: { claim: Claim; today: number; big?: boolean; you?: boolean }) {
  const s = linkState(claim, today), asked = (claim.agencyDay ?? 0) >= 1 ? claim.agencyDay! : null, no = claim.answer === "refused";
  const player = claim.playerDay && !no && s !== "stale";
  const steps = [
    { label: "Agency", text: claim.agencyDay != null ? on(claim.agencyDay) : "Not yet", ok: claim.agencyDay != null, bad: false, old: false },
    { label: you ? "You" : "Player", text: claim.playerDay ? (no ? `No, ${on(claim.playerDay)}` : on(claim.playerDay)) : asked ? (you ? "Your answer is next" : "Asked, waiting") : "Not yet", ok: !!player, bad: no || s === "disputed", old: s === "stale" },
    { label: "Program", text: claim.programDay && !no ? on(claim.programDay) : "Not yet", ok: !!claim.programDay && !no, bad: false, old: false },
  ];
  const size = big ? 30 : 22;
  return (
    <ol className="grid grid-cols-3">
      {steps.map((x, i) => (
        <li key={x.label} className="relative min-w-0 pr-2">
          {i < 2 ? <span aria-hidden className={`absolute right-0 h-[3px] ${steps[i + 1].ok && x.ok ? "bg-pine" : "bg-line"}`} style={{ left: size, top: size / 2 - 1 }} /> : null}
          <svg width={size} height={size} viewBox="0 0 22 22" className="relative block" role="img" aria-label={`${x.label}: ${x.ok ? "confirmed" : x.bad ? "open or no" : x.old ? "old" : "not confirmed"}`}>
            <circle cx="11" cy="11" r="9.6" className={x.ok ? "fill-pine stroke-pine" : x.bad ? "fill-badsoft stroke-bad" : x.old ? "fill-flagsoft stroke-warn" : "fill-card stroke-unknown"} strokeWidth="1.8" strokeDasharray={x.ok || x.bad || x.old ? undefined : "3 2.4"} />
            {x.ok ? <path d="M6.6 11.3l3 3 5.8-6.2" stroke="#fff" strokeWidth="2.3" fill="none" strokeLinecap="round" strokeLinejoin="round" /> : x.bad ? <path d={no ? "M8 8l6 6M14 8l-6 6" : "M11 6.4v5.4M11 15v.2"} className="stroke-bad" strokeWidth="2.2" strokeLinecap="round" fill="none" /> : x.old ? <path d="M11 6.8V11l3 2" className="stroke-warn" strokeWidth="2" strokeLinecap="round" fill="none" /> : null}
          </svg>
          <span className={`mt-1 block font-semibold leading-tight ${big ? "text-[15px]" : "text-[13.5px]"}`}>{x.label}</span>
          <span className={`block text-[13px] leading-snug ${x.bad ? "font-semibold text-bad" : "text-muted"}`}>{s === "disputed" && (x.label === "Player" || x.label === "You") ? "Two claims" : x.text}</span>
        </li>
      ))}
    </ol>
  );
}

export interface ClientRow { a: AthleteCard; claim: Claim; me?: Me; thread?: Thread }

/** Why this client needs the agent today, or nothing. */
export function reason({ a, claim, me, thread }: ClientRow, today: number): { rank: number; why: string } | null {
  const s = linkState(claim, today), last = thread?.messages.at(-1), asked = (claim.agencyDay ?? 0) >= 1 && (claim.playerDay ?? -999) < claim.agencyDay!;
  if (s === "disputed") return { rank: asked ? 5 : 0, why: asked ? `You asked him on ${on(claim.agencyDay!)}. His answer decides between you and ${claim.disputedBy}.` : `${claim.disputedBy} says it speaks for him too. Only he can settle it.` };
  if (last && waitsFor(thread, "agency") && enteredPortal(a, me)) return { rank: 1, why: `${PROGRAM} wrote ${today - last.day >= 3 ? `${today - last.day} days ago and has had no answer` : `on ${on(last.day)} and is waiting for your answer`}.` };
  if (s === "waiting") return { rank: asked ? 5 : 2, why: asked ? `You asked him on ${on(claim.agencyDay!)}. He has not answered yet.` : "He has not said yet that you speak for him." };
  if (s === "stale") return { rank: asked ? 5 : 3, why: asked ? `You asked him again on ${on(claim.agencyDay!)}.` : `He last confirmed ${today - claim.playerDay!} days ago. After ${STALE_DAYS} days programs stop trusting it.` };
  if (s === "refused") return { rank: 4, why: claim.disputedBy ? `He chose ${claim.disputedBy}. Programs see their name, not yours.` : "He says you do not speak for him. Programs no longer see your name with him." };
  return null;
}

function Row({ r, today, why, first }: { r: ClientRow; today: number; why?: string; first?: boolean }) {
  const { a, claim, thread } = r, s = linkState(claim, today), asked = (claim.agencyDay ?? 0) >= 1 && (claim.playerDay ?? -999) < claim.agencyDay!;
  const hero = a.id === HERO.football || a.id === HERO.basketball;
  const write = why && waitsFor(thread, "agency") && enteredPortal(a, r.me) && s !== "disputed";
  const ask = why && !asked && (s === "disputed" || s === "waiting" || s === "stale");
  return (
    <li className={`rowline grid items-center gap-x-6 gap-y-3 first:pt-1 last:pb-0 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)_170px] ${why ? "py-4" : "py-3"}`}>
      <div className="flex min-w-0 items-start gap-3">
        <Pos p={a.position} />
        <div className="min-w-0">
          <span className="flex flex-wrap items-baseline gap-x-2.5"><Link href={`/agency/clients/${a.id}`} className="font-display text-[17px] font-bold">{fullName(a)}</Link><span className="text-[13.5px] text-muted">{school(a)}</span></span>
          {why ? <span className="mt-1 block text-[14.5px]">{why}</span> : null}
          {enteredPortal(a, r.me) ? <span className="mt-1.5 block"><PortalBadge a={a} me={r.me} /></span> : null}
        </div>
      </div>
      <Confirmations claim={claim} today={today} />
      <div className="lg:justify-self-end">
        {write ? <Link className={`${first ? "btn" : "btn2"} btn-sm`} href={`/agency/messages?t=${thread!.id}`}>Answer them</Link>
          : ask ? <Act op="claim.ask" input={{ id: a.id }} label={s === "disputed" ? "Ask him to settle it" : s === "stale" ? "Ask him again" : "Ask him"} className={`${first ? "btn" : "btn2"} btn-sm`} />
          : hero && asked && !claim.answer ? <Link className="btn2 btn-sm" href="/player/agent">Answer as the player</Link> : null}
      </div>
    </li>
  );
}

const COUNT = ["Nobody needs", "One client needs", "Two clients need", "Three clients need", "Four clients need", "Five clients need", "Six clients need"];
export function ClientList({ rows, today }: { rows: ClientRow[]; today: number }) {
  const withWhy = rows.map((r) => ({ r, w: reason(r, today) }));
  const now = withWhy.filter((x) => x.w && x.w.rank < 5).sort((x, y) => x.w!.rank - y.w!.rank);
  const asked = withWhy.filter((x) => x.w && x.w.rank === 5);
  const fine = withWhy.filter((x) => !x.w);
  const count = rows.filter((r) => confirmed(linkState(r.claim, today))).length;
  return (
    <div className="stack" data-tour="clients">
      <Card title={`${COUNT[now.length] ?? `${now.length} clients need`} you today`} aside={`${count} of ${rows.length} have confirmed you themselves`}>
        {now.length ? <ul>{now.map(({ r, w }, i) => <Row key={r.a.id} r={r} today={today} why={w!.why} first={i === 0} />)}</ul> : <p>Every question is answered. <Link href="/agency/needs">See which teams will be short</Link></p>}
      </Card>
      {asked.length ? <Card title="Waiting for his answer" aside="Players answer in their own account, usually by the next day"><ul>{asked.map(({ r, w }) => <Row key={r.a.id} r={r} today={today} why={w!.why} />)}</ul></Card> : null}
      {fine.length ? <Card title="Nothing to do"><ul>{fine.map(({ r }) => <Row key={r.a.id} r={r} today={today} />)}</ul></Card> : null}
    </div>
  );
}
