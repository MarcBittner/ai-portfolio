import type { Metadata } from "next";
import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Mark } from "@/components/kit/fact";
import { Card, Head, SampleTag, Seg } from "@/components/kit/ui";
import { WhoSees } from "@/components/me/bits";
import { hero, on, sideRows, viewOf, yesterday, type Row } from "@/lib/me";
import { WINDOWS } from "@/lib/law";
import { ctx } from "@/lib/ui";

export const metadata: Metadata = { title: "Who sees what" };

/** His page as one viewer gets it: the public facts on top, then the seven things that can differ, in the same order on both sides. */
function Side({ title, badge, name, pos, facts, rows, other, className }: { title: string; badge: string; name: string; pos: string; facts: Row[]; rows: ReturnType<typeof sideRows>; other: ReturnType<typeof sideRows>; className: string }) {
  return (
    <section className={`overflow-hidden rounded-lg border-2 border-line bg-card ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-2 bg-deep px-4 py-3 text-white md:px-5"><h2 className="!text-[19px] !text-white">{title}</h2><span className="rounded bg-white/15 px-2 py-0.5 text-[13px] font-semibold">{badge}</span></div>
      <div className="border-b border-line bg-soft px-4 py-4 md:px-5">
        <div className="flex items-center gap-3"><span className="pos">{pos}</span><b className="font-display text-[18px]">{name}</b></div>
        <p className="mt-2 text-[14.5px] leading-relaxed">{facts.map((f, i) => <span key={f.key}>{i ? ", " : ""}{f.by === "player" ? <b className="whitespace-nowrap"><Mark by="player" size={13} /> {f.value}</b> : f.value}</span>)}</p>
      </div>
      <ul className="px-4 py-1 md:px-5">
        {rows.map((r, i) => {
          const differs = (r.value ?? "") !== (other[i].value ?? "");
          return (
            <li key={r.key} className="rowline grid min-h-[54px] grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] items-center gap-3 py-2">
              <span className="text-[14.5px] font-semibold">{r.label}</span>
              {r.value ? <span className={`break-words rounded-md px-2.5 py-1.5 text-[14px] font-semibold leading-snug ${differs ? "bg-flagsoft" : "bg-moss"}`}>{r.value.length > 90 ? `${r.value.slice(0, 88)}...` : r.value}</span> : <span className="px-2.5 text-[14px] text-unknown">Not shown</span>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  const h = await hero(c), { a, me, name } = h;
  const month = WINDOWS[c.sport].text.split(" ")[0];
  const other = viewOf("other", a, me, h.claim, h.flags), school = viewOf("school", a, me, h.claim, h.flags), before = yesterday(a, me, h.flags);
  const isFact = (r: Row) => ["position", "class", "height", "weight", "school", "home_town", "stat"].includes(r.key);
  const o = sideRows(other), s = sideRows(school), b = sideRows(before);
  const fixed = school.filter((r) => isFact(r) && r.by === "player").map((r) => r.label.toLowerCase());
  const changed = s.filter((r, i) => (r.value ?? "") !== (b[i].value ?? "")).length;
  const tab = sp.view === "school" ? "school" : "other";
  const told = me.entered ? on(me.enteredDay ?? 1) : "";
  return (
    <div className="stack">
      <Head title="Who sees what" lead="Who learns that I may leave?"><SampleTag /></Head>
      <Card tour="me-soon">
        {me.entered ? (
          <>
            <h2 className="!text-[26px]">You are entering the portal</h2>
            <p className="mb-4 mt-1.5 text-[16px]">You told {a.cur_name} on {told}. A school has two business days to post the name. Here it was posted the same day.</p>
            <WhoSees items={[{ who: "You", sees: true, text: `Sent ${told}` }, { who: a.cur_name ?? "Your school", sees: true, text: `Told ${told}` }, { who: "Other programs", sees: true, text: `Posted ${told}` }, { who: "Agents", sees: true, text: `Posted ${told}` }]} />
            <p className="mt-4 flex flex-wrap items-center gap-3"><Link className="btn2" href={`/coach/messages?player=${h.id}`}>See the message box coaches get</Link><span className="muted">It was closed until today.</span></p>
          </>
        ) : (
          <>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-x-8 gap-y-3">
              <div>
                <h2 className="!text-[26px]">Entering in {month}: only you see this</h2>
                <p className="mt-1.5 text-[16px]">{me.enteringSoon ? "It is on. Your page helps you get ready, and nobody else can tell." : "Turn it on when you start to think about it. Nobody else can tell."}</p>
              </div>
              <Act op="me.soon" input={{ on: !me.enteringSoon }} label={me.enteringSoon ? "Turn it off" : "Turn it on"} className={me.enteringSoon ? "btn2" : "btn"} />
            </div>
            <WhoSees items={[{ who: "You", sees: true, text: me.enteringSoon ? `Entering in ${month}: on` : `Entering in ${month}: off` }, { who: a.cur_name ?? "Your school", sees: false, text: "Sees nothing" }, { who: "Other programs", sees: false, text: "See nothing" }, { who: "Agents", sees: false, text: "See nothing" }]} />
            {sp.tell ? (
              <div className="mt-4 rounded-lg bg-flagsoft p-4 md:p-5">
                <h3 className="!text-[19px]">This is the step your school hears about</h3>
                <p className="mt-1.5">You give {a.cur_name} written notice. It then has two business days to put your name in the portal. The window is {WINDOWS[c.sport].text}. Once the notice is sent, you can&apos;t count on your place at {a.cur_name}.</p>
                <p className="mt-1.5 text-[13.5px] text-muted">This is a demonstration, so you can send it on any day and see what changes.</p>
                <div className="mt-4 flex flex-wrap gap-3"><Act op="me.enter" label="Send the notice" className="btn" then="/player/privacy" /><Link className="btn2" href="/player/privacy" scroll={false}>Not now</Link></div>
              </div>
            ) : (
              <p className="mt-4 flex flex-wrap items-center gap-3"><Link className="btn2" href="/player/privacy?tell=1" scroll={false}>Tell my school</Link><span className="muted">Only when you really mean to enter.</span></p>
            )}
          </>
        )}
      </Card>
      <div data-tour="me-views" className="stack">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
          <h2 className="!text-[24px]">Your page, from both sides</h2>
          <p className="text-[14.5px] text-muted">{me.entered ? "Both sides now know. Yellow is what only one of them gets." : "Yellow is what only one side gets."}</p>
        </div>
        <div className="md:hidden"><Seg label="Whose picture" items={[{ href: "/player/privacy", label: "Other programs", on: tab === "other" }, { href: "/player/privacy?view=school", label: "My school", on: tab === "school" }]} /></div>
        <div className="grid items-start gap-4 md:grid-cols-2">
          <Side title="Other programs" badge={o.some((r) => r.value) ? `${o.filter((r) => r.value).length} of 7 shared by you` : "Public facts only"} name={name} pos={a.position} facts={other.filter(isFact)} rows={o} other={s} className={tab === "other" ? "" : "max-md:hidden"} />
          <Side title={a.cur_name ?? "My school"} badge={changed ? `Knows since ${told}` : fixed.length ? `Same page, ${fixed.join(" and ")} corrected` : "Same page as yesterday"} name={name} pos={a.position} facts={school.filter(isFact)} rows={s} other={o} className={tab === "school" ? "" : "max-md:hidden"} />
        </div>
        <p className="muted !max-w-none">{me.entered ? "Your school learned it from your notice." : `Claiming your page, your film, your words and your agent change nothing for ${a.cur_name}. It has your classes and health from its own records.`}</p>
      </div>
    </div>
  );
}
