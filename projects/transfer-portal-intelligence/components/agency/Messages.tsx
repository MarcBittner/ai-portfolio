import Link from "@/components/Link";
import { Empty, Head, Pos, SampleTag } from "@/components/kit/ui";
import { AGENT_PERSON, CLASS_WORD, CLOSED, COACH_PERSON, enteredPortal, fullName, roster, isSample, newThread, on, PROGRAM, school, threads, waitsFor } from "@/lib/agency";
import { MY_AGENCY } from "@/lib/priv";
import { athleteCard } from "@/lib/queries";
import { read, type Message } from "@/lib/store";
import { ctx, playerHref, sampleSport } from "@/lib/ui";
import { Composer } from "./Composer";

const QUICK = {
  agency: ["He can visit that week. Which day suits you?", "I will ask him today.", "Please send the visit plan in writing."],
  coach: ["Can he visit in the week of January 5?", "May we send our film notes?", "Thank you. We will answer tomorrow."],
};

/** One set of conversations, seen from the program or from the agency. */
export async function Messages({ side, open, player }: { side: "coach" | "agency"; open?: string; player?: string }) {
  const c = await ctx();
  const [{ items, cards }, me] = await Promise.all([threads(c), read("me")]);
  const mine = items.filter((t) => t.between.includes(side === "coach" ? PROGRAM : MY_AGENCY));
  // "Send a message" on a player's page lands here with his number, before anything has been written.
  if (side === "coach" && player && /^a\d+$/.test(player) && !mine.some((x) => x.athleteId === player)) {
    const [p, r] = await Promise.all([athleteCard(c.vid, c.day, player), roster(c)]);
    if (p && p.sport === sampleSport(c.sport)) { cards.set(p.id, p); mine.unshift(newThread(p, r.claims[p.id])); }
  }
  const t = mine.find((x) => (player ? x.athleteId === player : x.id === open)) ?? mine[0];
  const base = side === "coach" ? "/coach/messages" : "/agency/messages";
  const a = t ? cards.get(t.athleteId!)! : null;
  const isOpen = a ? enteredPortal(a, me[a.id]) : false;
  const writer = (m: Message) => m.from === "coach" ? { name: `${COACH_PERSON}, ${PROGRAM}`, checked: "school email and staff listing" }
    : m.from === "agency" ? { name: t!.between.includes(MY_AGENCY) ? `${AGENT_PERSON}, ${MY_AGENCY}` : `An agent, ${t!.between.find((b) => b !== PROGRAM)}`, checked: "background, contract and credentials" }
    : m.from === "player" ? { name: a ? fullName(a) : "The player", checked: "his own account" } : { name: "Firsthand", checked: "automatic note" };
  const last = t?.messages.at(-1), waited = last ? c.day - last.day : 0;
  return (
    <div className="stack">
      <Head title="Messages" lead={side === "coach" ? "Who have we written to about a player, and who is waiting?" : "Which programs have written about your clients, and who is waiting?"}><SampleTag /></Head>
      {!t || !a ? <Empty title="No conversations yet">{side === "coach" ? "A conversation can start once a player has entered the portal." : "Open a client who is in the portal and write to the program from his page."}</Empty> : (
        <div className="grid items-start gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
          <nav aria-label="Conversations" className="card !p-2">
            {mine.map((x) => {
              const p = cards.get(x.athleteId!)!, l = x.messages.at(-1), shut = !enteredPortal(p, me[p.id]);
              return (
                <Link key={x.id} href={`${base}?t=${x.id}`} scroll={false} aria-current={x.id === t.id ? "true" : undefined} className={`block rounded-md px-3 py-2.5 no-underline ${x.id === t.id ? "bg-accentsoft" : "hover:bg-soft"}`}>
                  <span className="flex items-center gap-2"><Pos p={p.position} /><span className="font-semibold text-ink">{fullName(p)}</span></span>
                  <span className="mt-1 block text-[13px] text-muted">{shut ? "Closed: not in the portal" : !l ? "Nothing written yet" : l.from === side ? `You wrote, ${on(l.day)}` : waitsFor(x, side) ? `Waiting for you since ${on(l.day)}` : `They answered, ${on(l.day)}`}</span>
                </Link>
              );
            })}
          </nav>
          <section className="card flex flex-col gap-3.5">
            <div className="flex flex-wrap items-start justify-between gap-2 border-b border-line pb-3">
              <div>
                <h2>{isOpen ? t.subject : fullName(a)}</h2>
                <p className="muted">About <Link href={side === "coach" ? playerHref(a.id) : `/agency/clients/${a.id}`}>{fullName(a)}</Link>, {CLASS_WORD[a.cls] ?? a.cls} {a.position}, {school(a)}</p>
              </div>
              <p className="muted">Between {t.between.join(" and ")}</p>
            </div>
            {!isOpen ? <Empty title="This box is closed">{CLOSED}</Empty> : <>
              {waited >= 3 && last ? <p className="rounded-md border border-[#ecd48b] bg-flagsoft px-3 py-2 text-[14px] font-semibold">{waitsFor(t, side) ? "No answer for three days. They are waiting for you." : "No answer from them for three days or more."}</p> : null}
              {t.messages.length ? (
                <ol className="flex flex-col gap-3">
                  {t.messages.map((m, i) => {
                    const w = writer(m), own = m.from === side, sample = isSample(m.text);
                    return (
                      <li key={i} className={`max-w-[92%] md:max-w-[76%] ${own ? "self-end" : "self-start"}`}>
                        <span className="block text-[13px] font-semibold">{w.name}</span>
                        <span className="block text-[12.5px] text-muted">Checked: {w.checked}</span>
                        <p className={`mt-1 rounded-lg border px-3.5 py-2.5 ${own ? "border-[#b6d6c5] bg-moss" : "border-line bg-soft"}`}>{m.text}</p>
                        <span className="mt-0.5 block text-[12.5px] text-muted">{on(m.day)}{sample ? ", sample reply" : ""}</span>
                      </li>
                    );
                  })}
                </ol>
              ) : <p className="muted">Nothing written yet. Start with a short question.</p>}
              <Composer key={t.id} thread={t.id} side={side} quick={QUICK[side]} />
            </>}
          </section>
        </div>
      )}
    </div>
  );
}
