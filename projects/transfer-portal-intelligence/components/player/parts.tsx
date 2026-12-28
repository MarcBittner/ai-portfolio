"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { act } from "../Act";
import { setUi } from "../Shell";

/** The law switch, standing beside the facts it changes. */
export function LawSwitch({ law }: { law: "unsigned" | "signed" }) {
  const router = useRouter();
  return (
    <div className="seg !bg-white" role="group" aria-label="Which rule applies">
      {([["unsigned", "Today's rule"], ["signed", "Law signed"]] as const).map(([k, t]) => <button key={k} type="button" aria-pressed={law === k} onClick={() => { setUi({ law: k }); router.refresh(); }}>{t}</button>)}
    </div>
  );
}
/** "Wrong fact? A person answers." One short form for a coach and for the player. */
export function WrongFact({ id, name, by, fields, start = false }: { id: string; name: string; by: "coach" | "player"; fields: { field: string; now: string }[]; start?: boolean }) {
  const router = useRouter();
  const [open, setOpen] = useState(start), [field, setField] = useState(fields[0]?.field ?? ""), [to, setTo] = useState(""), [msg, setMsg] = useState("");
  const now = fields.find((f) => f.field === field)?.now ?? "";
  if (!open) return <button type="button" className="btn-quiet" onClick={() => setOpen(true)}>Wrong fact? A person answers.</button>;
  return (
    <form className="flex flex-wrap items-end gap-3 rounded-lg bg-soft p-3.5" onSubmit={async (e) => {
      e.preventDefault();
      if (!to.trim()) { setMsg("Write what it should be."); return; }
      const r = await act("flag.raise", { id, name, by, field, from: now, to });
      setMsg(r.error ?? "Sent. A person checks it with the school."); setTo(""); router.refresh();
    }}>
      <label className="field">Which fact<select value={field} onChange={(e) => setField(e.target.value)}>{fields.map((f) => <option key={f.field} value={f.field}>{f.field}: {f.now}</option>)}</select></label>
      <label className="field">It should be<input value={to} onChange={(e) => setTo(e.target.value)} placeholder={now} maxLength={60} className="w-[150px]" /></label>
      <button className="btn" type="submit">Send</button>
      <span className="basis-full text-[13.5px] text-muted" aria-live="polite">{msg}</span>
    </form>
  );
}
/** Adds a player to the staff's board together with the reason. */
export function AddToBoard({ id, name, pos, on, reasons }: { id: string; name: string; pos: string; on: boolean; reasons: string[] }) {
  const router = useRouter();
  const [why, setWhy] = useState(reasons[0] ?? ""), [busy, setBusy] = useState(false);
  if (on) return <div className="flex flex-wrap items-center gap-3"><b className="text-pine">On the board</b><a href="/coach/board" className="btn btn-sm">Open the board</a><button type="button" className="btn-quiet" onClick={async () => { await act("board.remove", { id }); router.refresh(); }}>Take him off</button></div>;
  return (
    <form className="flex flex-col gap-2.5" onSubmit={async (e) => { e.preventDefault(); setBusy(true); await act("board.add", { id, name, pos, why }); router.refresh(); setBusy(false); }}>
      <label className="field">Why is he on the list?<input value={why} onChange={(e) => setWhy(e.target.value)} maxLength={160} /></label>
      <button className="btn" disabled={busy}>{busy ? "Adding" : "Add to our board"}</button>
    </form>
  );
}
