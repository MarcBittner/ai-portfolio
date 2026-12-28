import type { Metadata } from "next";
import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Confirmations } from "@/components/agency/ClientList";
import { Card, Head, SampleTag } from "@/components/kit/ui";
import { OtherAgency } from "@/components/me/forms";
import { LawSwitch } from "@/components/player/parts";
import { hero, on } from "@/lib/me";
import { LAW } from "@/lib/law";
import { ctx, playerHref } from "@/lib/ui";

export const metadata: Metadata = { title: "My agent" };

export default async function Page() {
  const c = await ctx(), h = await hero(c), { me } = h, x = h.claim!;
  const open = !x.answer, two = open && !!x.disputedBy, yes = x.answer === "confirmed";
  return (
    <div className="stack">
      <Head title="My agent" lead="Who may say that they speak for me?"><SampleTag /></Head>
      <Card>
        <div className="grid items-center gap-x-10 gap-y-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
          <div>
            <h2 className="!text-[28px]">{two ? "Two agencies say they represent you" : open ? `${x.agency} says it represents you. Is that right?` : yes ? `${x.agency} speaks for you` : `You said no to ${x.agency}`}</h2>
            <p className="mt-2 text-[16px]">{two ? `${x.agency} and ${x.disputedBy}. No program sees either name until you choose.` : open ? "No program sees their name until you say yes." : yes ? `You said so on ${on(x.playerDay ?? 1)}. Other programs see it now. ${me.entered ? "Your school sees it too, since you entered." : "Your school does not, unless you enter the portal."}` : "They can't list you as a client, and no program sees their name with yours."}</p>
            <div className="mt-5 flex flex-wrap gap-3">
              {two ? <><Act op="me.agent" input={{ answer: "yes" }} label={`${x.agency} represents me`} className="btn2" /><Act op="me.agent" input={{ answer: "other" }} label={`${x.disputedBy} represents me`} className="btn2" /><Act op="me.agent" input={{ answer: "no" }} label="Neither of them" className="btn2" /></>
                : open ? <><Act op="me.agent" input={{ answer: "yes" }} label="Yes, they do" className="btn" /><Act op="me.agent" input={{ answer: "no" }} label="No, they don't" className="btn2" /><OtherAgency /></>
                : yes ? <Act op="me.agent" input={{ answer: "no" }} label="They no longer represent me" className="btn2" /> : <Act op="me.agent" input={{ answer: "yes" }} label="Change to yes" className="btn2" />}
            </div>
          </div>
          <Confirmations claim={x} today={c.day} big you />
        </div>
        {yes ? <p className="muted mt-5 border-t border-line pt-3 !max-w-none">Your yes counts for 90 days, until {on((x.playerDay ?? 1) + 90)}. Then you are asked again. <Link href={playerHref(h.id)}>See it on your page, as a coach</Link></p> : null}
      </Card>
      <Card title="What may an agent charge me?" aside={<LawSwitch law={c.law} />}>
        <p className="font-display text-[22px] font-bold">{c.law === "signed" ? "At most 5% of an endorsement deal" : "No federal limit today"}</p>
        <p className="mt-1">{c.law === "signed" ? "The new law caps what an agent takes from your endorsement deals." : "The new law would cap it at 5% of an endorsement deal. It was not signed when we last looked, December 28."} <a href={LAW.rules[0].url}>S. 4668, section 117</a></p>
      </Card>
    </div>
  );
}
