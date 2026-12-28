"use client";
import Link from "@/components/Link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { BoardColumn, BoardItem } from "@/lib/store";
import { act } from "../Act";

const COLUMNS: [BoardColumn, string][] = [["watching", "Watching"], ["talking", "Talking"], ["offer", "Offer out"], ["signed", "Signed"]];
const date = (d: string) => new Date(`${d}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });

function PlayerCard({ it, column, send }: { it: BoardItem; column: number; send: (op: string, input: Record<string, unknown>) => Promise<void> }) {
  const [edit, setEdit] = useState(false), [why, setWhy] = useState(it.why);
  const next = COLUMNS[column + 1], prev = COLUMNS[column - 1];
  return (
    <li className="rounded-lg border border-line bg-card p-3 shadow-card" draggable={!edit} onDragStart={(e) => e.dataTransfer.setData("text/plain", it.id)}>
      <div className="flex items-center gap-2">
        {it.pos ? <span className="pos">{it.pos}</span> : null}
        <Link href={`/players/${it.id.replace(":", "-")}`} className="min-w-0 font-display text-[16px] font-bold leading-tight">{it.name}</Link>
      </div>
      {edit ? (
        <form className="mt-2 flex flex-col gap-2" onSubmit={async (e) => { e.preventDefault(); await send("board.move", { id: it.id, column: it.column, why }); setEdit(false); }}>
          <label className="field">Why is he on the list?<textarea value={why} onChange={(e) => setWhy(e.target.value)} maxLength={200} rows={3} /></label>
          <div className="flex gap-2"><button className="btn btn-sm" type="submit">Save reason</button><button type="button" className="btn2 btn-sm" onClick={() => { setWhy(it.why); setEdit(false); }}>Cancel</button></div>
        </form>
      ) : <p className="mt-2 text-[15px] font-semibold leading-snug">{it.why}</p>}
      <p className="muted mt-1">Added by {it.by === "You" ? "you" : it.by}, {date(it.at)}</p>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
        {next ? <button type="button" className="btn2 btn-sm" onClick={() => send("board.move", { id: it.id, column: next[0] })}>Move to {next[1]}</button> : null}
        {prev ? <button type="button" className="btn-quiet min-h-[34px]" onClick={() => send("board.move", { id: it.id, column: prev[0] })}>Back to {prev[1]}</button> : null}
        <span className="flex basis-full gap-3">{!edit ? <button type="button" className="btn-quiet min-h-[34px]" onClick={() => setEdit(true)}>Edit</button> : null}
        <button type="button" className="btn-quiet min-h-[34px]" onClick={() => send("board.remove", { id: it.id })}>Take off</button></span>
      </div>
    </li>
  );
}

export function BoardColumns({ items }: { items: BoardItem[] }) {
  const router = useRouter();
  const [err, setErr] = useState("");
  const send = async (op: string, input: Record<string, unknown>) => {
    const r = await act(op, input).catch(() => ({ error: "No connection. Please try again." }));
    setErr(r.error ?? "");
    router.refresh();
  };
  return (
    <>
      {err ? <p className="text-bad" role="alert">{err}</p> : null}
      <div className="grid grid-cols-1 items-start gap-3 md:grid-cols-2 xl:grid-cols-4" data-tour="board">
        {COLUMNS.map(([key, title], i) => {
          const mine = items.filter((x) => x.column === key);
          return (
            <section key={key} className="rounded-lg bg-[#e3e8e4] p-2.5" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const id = e.dataTransfer.getData("text/plain"); if (items.some((x) => x.id === id && x.column !== key)) void send("board.move", { id, column: key }); }}>
              <h2 className="mb-2 px-1 !text-[16px]">{title} <span className="num font-semibold text-muted">{mine.length}</span></h2>
              {mine.length ? <ul className="flex flex-col gap-2.5">{mine.map((it) => <PlayerCard key={it.id} it={it} column={i} send={send} />)}</ul> : <p className="muted px-1 pb-1">{key === "watching" ? "Nobody yet." : "Drag a card here, or press Move."}</p>}
            </section>
          );
        })}
      </div>
    </>
  );
}
