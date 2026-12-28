import type { Metadata } from "next";
import { Act } from "@/components/Act";
import { Card, Head, SampleTag } from "@/components/kit/ui";
import { classLine, hero, on } from "@/lib/me";
import { priv } from "@/lib/priv";
import { ctx } from "@/lib/ui";

export const metadata: Metadata = { title: "Classes" };

const WHO = [["me", "Only me", "No program sees them here."], ["asked", "A program that asks", "Each one waits for your yes."], ["programs", "Every program", "Shown on your page."]] as const;

export default async function Page() {
  const c = await ctx(), h = await hero(c), { a, me } = h, p = priv(a);
  return (
    <div className="stack">
      <Head title="Classes" lead="How far am I toward my degree, and who may see it?"><SampleTag /></Head>
      <Card>
        <div className="grid items-end gap-x-10 gap-y-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
          <div>
            <p className="font-display text-[34px] font-extrabold leading-none text-deep">{p.credits} of 120 credits</p>
            <p className="mt-2 text-[16px]">{p.major}, grade average <b className="num">{p.gpa.toFixed(2)}</b></p>
          </div>
          <div>
            <div className="h-[34px] overflow-hidden rounded-[5px] border border-dashed border-[#8fa297] bg-soft" aria-hidden><div className="h-full bg-accent" style={{ width: `${Math.min(100, (100 * p.credits) / 120)}%` }} /></div>
            <p className="mt-2 text-[14.5px] text-muted">{Math.max(0, 120 - p.credits)} credits to go. A new school decides which of yours it takes.</p>
          </div>
        </div>
      </Card>
      <Card title="Who may see your classes?" aside={`${a.cur_name} has them already, whatever you choose`}>
        <div className="grid gap-3 md:grid-cols-3">
          {WHO.map(([k, t, d]) => (
            <div key={k} className={`flex items-center justify-between gap-3 rounded-lg border-2 p-4 md:flex-col md:items-start ${me.academics === k ? "border-pine bg-moss" : "border-line"}`}>
              <div><b className="font-display text-[17px]">{t}</b><p className="text-[14px] text-muted">{d}</p></div>
              {me.academics === k ? <span className="inline-flex min-h-[34px] items-center text-[14.5px] font-bold text-pine">Your choice</span> : <Act op="me.classes" input={{ who: k }} label="Choose" className="btn2 btn-sm" />}
            </div>
          ))}
        </div>
        {me.academics === "asked" ? <div className="mt-5 border-t border-line pt-4">
          <h3>{me.entered ? "A program is asking" : "This is how it looks when a program asks"}</h3>
          {!me.entered ? <p className="muted">An example. Programs can ask only after you enter the portal.</p> : null}
          <div className="mt-3 rounded-lg bg-soft p-4">
                <p><b>Stonebridge University</b> asks to see: {classLine(a)}.</p>
                {me.askAnswer ? (
                  <div className="mt-3 flex flex-wrap items-center gap-3"><b className="text-pine">{me.askAnswer === "yes" ? "You said yes" : "You said no"} on {on(me.askDay ?? 1)}.</b><Act op="me.request" input={{}} label="Take the answer back" className="btn-quiet" /></div>
                ) : (
                  <div className="mt-3 flex flex-wrap gap-3"><Act op="me.request" input={{ answer: "yes" }} label="Show them my classes" className="btn" /><Act op="me.request" input={{ answer: "no" }} label="Say no" className="btn2" /></div>
                )}
          </div>
        </div> : null}
      </Card>
    </div>
  );
}
