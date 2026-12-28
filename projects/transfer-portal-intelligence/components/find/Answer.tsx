"use client";
import Link from "@/components/Link";
import { useEffect, useRef, useState } from "react";
import { Act } from "@/components/Act";

export interface Shown { answer: string; picks: { id: string; name: string; pos?: string; school?: string; why: string }[]; cant: string[]; gap?: string; by?: string }

/** True when the new words take no more room than the old ones, so nothing below them moves. */
function fits(el: Element | null, text: string) {
  if (!(el instanceof HTMLElement)) return false;
  const c = el.cloneNode() as HTMLElement;
  c.textContent = text;
  Object.assign(c.style, { position: "absolute", visibility: "hidden", width: `${el.clientWidth}px`, minHeight: "0" });
  el.parentElement!.append(c);
  const ok = c.offsetHeight <= el.offsetHeight;
  c.remove();
  return ok;
}

/** The answer made by rules is final in its names and order. A model may only word it better, and only where its words fit. */
export function Answer({ first, ask, onBoard }: { first: Shown; ask: { question: string; filters: string; world: "real" | "sample" } | null; onBoard: string[] }) {
  const [a, setA] = useState(first);
  const [busy, setBusy] = useState(!!ask);
  const box = useRef<HTMLElement>(null);
  const key = JSON.stringify(ask);
  useEffect(() => {
    setA(first);
    if (key === "null") return;
    let live = true;
    setBusy(true);
    fetch("/api/ask", { method: "POST", headers: { "content-type": "application/json" }, body: key })
      .then((r) => r.text())
      .then((t) => {
        const d = JSON.parse(t.trim().split("\n").pop()!) as Shown & { error?: string };
        if (!live || d.error || !d.answer || !d.by) return;
        const at = (k: string) => box.current?.querySelector(`[data-say="${k}"]`) ?? null;
        const answer = fits(at("answer"), d.answer) ? d.answer : first.answer;
        const picks = first.picks.map((p) => {
          const why = d.picks.find((x) => x.id === p.id)?.why;
          return why && fits(at(p.id), why) ? { ...p, why } : p;
        });
        const used = answer !== first.answer || picks.some((p, i) => p.why !== first.picks[i].why);
        setA({ ...first, answer, picks, by: used ? d.by : "" });
      })
      .catch(() => {})
      .finally(() => { if (live) setBusy(false); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, first.answer]);
  return (
    <section ref={box} className="overflow-hidden rounded-lg border border-line bg-card shadow-card" data-tour="answer" aria-live="polite">
      <div className="h-2 bg-accent" />
      <div className="grid lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="p-4 md:p-6">
          <div className="grid font-display text-[20px] md:text-[25px] font-extrabold leading-[1.2] text-deep">
            <p data-say="answer" className="min-h-[2lh] !max-w-none [grid-area:1/1]">{a.answer}</p>
            {ask ? <p aria-hidden className="invisible !max-w-none [grid-area:1/1]">{first.answer} Room for some thirty letters.</p> : null}
          </div>
          {a.gap ? <p className="mt-3 rounded-md bg-flagsoft px-3 py-2 text-[14.5px] font-semibold lg:hidden">{a.gap}</p> : null}
          {a.picks.length ? (
            <ol className="mt-3 flex flex-col">
              {a.picks.map((p, i) => (
                <li key={p.id} className="rowline grid grid-cols-[26px_minmax(0,1fr)] items-center gap-x-2 gap-y-1 py-2.5 sm:grid-cols-[26px_minmax(0,1fr)_auto]">
                  <span className="num self-start font-display text-[19px] font-extrabold leading-[1.35] text-accent">{i + 1}</span>
                  <span className="min-w-0"><Link className="font-display text-[17px] font-bold" href={`/players/${p.id.replace(":", "-")}`}>{p.name}</Link>{p.school ? <span className="text-muted"> {p.school}</span> : null}<span data-say={p.id} className="block text-[14.5px]">{p.why}</span></span>
                  <span className="col-start-2 sm:col-start-3">{onBoard.includes(p.id) ? <Link href="/coach/board" className="btn-quiet">On our board</Link> : <Act op="board.add" input={{ id: p.id, name: p.name, pos: p.pos ?? "", why: p.why.replace(/\.$/, "") }} label="Add to our board" busy="Adding" done="On our board" />}</span>
                </li>
              ))}
            </ol>
          ) : null}
          {a.picks.length ? <p className="muted mt-2 min-h-[1lh]">{busy ? "AI is reading these rows. The names are final." : a.by ? `Worded by ${a.by}, checked against the rows.` : "Made by rules from the rows below."}</p> : null}
        </div>
        <aside className="border-t border-[#ecd48b] bg-flagsoft p-4 md:p-6 lg:border-l lg:border-t-0">
          <h2>What this can&apos;t tell you</h2>
          {a.gap ? <p className="mt-3 hidden font-display text-[18px] font-bold leading-snug text-deep lg:block">{a.gap}</p> : null}
          <ul className="mt-2.5 flex flex-col gap-2.5 text-[14px] leading-snug">{a.cant.filter((c) => c !== a.gap).map((c) => <li key={c}>{c}</li>)}</ul>
        </aside>
      </div>
    </section>
  );
}
