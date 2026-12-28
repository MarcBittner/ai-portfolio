"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { act } from "@/components/Act";

export function SaveSearch({ suggested, ask, params }: { suggested: string; ask: string; params: string }) {
  const router = useRouter();
  const [open, setOpen] = useState(false), [name, setName] = useState(suggested), [msg, setMsg] = useState(""), [busy, setBusy] = useState(false);
  if (!open) return <button type="button" className="btn2 btn-sm" onClick={() => setOpen(true)}>Save as a smart list</button>;
  return (
    <form className="flex w-full basis-full flex-wrap items-end gap-2 rounded-lg bg-soft p-3.5" onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true);
      const r = await act("list.save", { name, ask, params });
      if (r.error) { setMsg(r.error); setBusy(false); } else router.push("/coach/lists");
    }}>
      <label className="field min-w-0 flex-1 basis-[220px]">Name of the list<input autoFocus value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /></label>
      <button className="btn" disabled={busy}>{busy ? "Saving" : "Save list"}</button>
      <button type="button" className="btn2" onClick={() => setOpen(false)}>Cancel</button>
      {msg ? <span className="basis-full text-[13.5px] text-bad" role="alert">{msg}</span> : null}
    </form>
  );
}
