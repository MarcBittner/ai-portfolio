"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";

export function NoteEditor({ athleteId, status, note }: { athleteId: string; status: string | null; note: string | null }) {
  const router = useRouter();
  const [s, setS] = useState(status ?? "");
  const [n, setN] = useState(note ?? "");
  const [msg, setMsg] = useState("");
  return (
    <div className="row">
      <label>Status
        <select value={s} onChange={(e) => setS(e.target.value)}>
          <option value="">No status</option><option value="evaluating">Evaluating</option><option value="contacted">Contacted</option><option value="offered">Offered</option>
        </select>
      </label>
      <label style={{ flex: "1 1 220px" }}>Coach note
        <input value={n} maxLength={500} onChange={(e) => setN(e.target.value)} placeholder="What do you want to remember?" />
      </label>
      <button type="button" className="sec" onClick={async () => {
        const r = await fetch("/api/notes", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ athlete_id: athleteId, status: s, note: n }) });
        setMsg(r.ok ? "Saved" : (await r.json()).error);
        if (r.ok) router.refresh();
      }}>Save</button>
      {msg ? <span className="muted">{msg}</span> : null}
    </div>
  );
}
