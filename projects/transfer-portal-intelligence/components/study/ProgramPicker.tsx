"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { setUi } from "../Shell";

export function ProgramPicker({ teams, chosen }: { teams: { id: string; name: string; conference: string | null }[]; chosen: string | null }) {
  const router = useRouter();
  const [q, setQ] = useState(""), [open, setOpen] = useState(!chosen);
  if (!open) return <button type="button" className="btn-quiet min-h-[34px]" onClick={() => setOpen(true)}>Change program</button>;
  const found = q.trim().length > 1 ? teams.filter((t) => t.name.toLowerCase().includes(q.trim().toLowerCase())).slice(0, 8) : [];
  return (
    <div className="w-full">
      <label className="field">Which program are you?<input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Type a school name" autoComplete="off" /></label>
      {found.length ? <ul className="mt-2">{found.map((t) => <li key={t.id} className="rowline"><button type="button" className="flex min-h-[40px] w-full items-center justify-between gap-3 text-left hover:bg-soft" onClick={() => { setUi({ program: t.id }); setOpen(false); setQ(""); router.refresh(); }}><b>{t.name}</b><span className="muted">{t.conference}</span></button></li>)}</ul> : null}
      {q.trim().length > 1 && !found.length ? <p className="muted mt-2">No school by that name in this sport.</p> : null}
    </div>
  );
}
