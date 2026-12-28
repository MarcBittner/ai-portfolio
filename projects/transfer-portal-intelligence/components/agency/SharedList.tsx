import { Confirmations } from "./ClientList";
import { Badge, Pos } from "@/components/kit/ui";
import { CLASS_WORD, enteredPortal, fullName, school, AGENT_PERSON } from "@/lib/agency";
import { statText } from "@/lib/domain";
import { MY_AGENCY } from "@/lib/priv";
import type { AthleteCard } from "@/lib/queries";
import type { Claim, Me } from "@/lib/store";

/** The list exactly as a program opens it. */
export function SharedList({ title, note, rows, today }: { today: number; title: string; note: string; rows: { a: AthleteCard; claim: Claim; me?: Me }[] }) {
  return (
    <article className="card !p-0">
      <header className="rounded-t-lg border-b border-line bg-soft p-4 md:p-5">
        <div className="flex flex-wrap items-center gap-2"><Badge kind="committed">Agency checked: background, contract, credentials</Badge><span className="text-[13px] text-muted">Nov 12, 2026</span><Badge kind="sample">Invented</Badge></div>
        <h2 className="mt-2.5 !text-[24px]">{title}</h2>
        <p className="muted">From {AGENT_PERSON}, {MY_AGENCY}</p>
        {note ? <p className="mt-2 whitespace-pre-line">{note}</p> : null}
      </header>
      <ul className="px-4 md:px-5">
        {rows.map(({ a, claim, me }) => (
          <li key={a.id} className="rowline grid gap-x-5 gap-y-1.5 py-3.5 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <div className="flex items-start gap-3">
              <Pos p={a.position} />
              <div>
                <span className="block font-display text-[17px] font-bold">{fullName(a)}</span>
                <span className="block text-[13.5px] text-muted">{CLASS_WORD[a.cls] ?? a.cls}, {school(a)}. {Math.floor(a.height / 12)}&apos;{a.height % 12}&quot;, {a.weight} lb, {statText(a.stat_value, a.stat_label)}</span>
                {enteredPortal(a, me) ? <Badge kind="portal">In the portal</Badge> : null}
              </div>
            </div>
            <Confirmations claim={claim} today={today} />
          </li>
        ))}
      </ul>
      {!rows.length ? <p className="px-5 py-6 text-center">No client is chosen. Tick at least one.</p> : null}
      <footer className="border-t border-line px-4 py-3 text-[13px] text-muted md:px-5">A player is on this list only after he has confirmed the agency himself. Wrong fact? A person answers.</footer>
    </article>
  );
}
