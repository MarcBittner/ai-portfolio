"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { act } from "../Act";

export function Composer({ thread, side, quick }: { thread: string; side: "coach" | "agency"; quick: string[] }) {
  const router = useRouter();
  const [text, setText] = useState(""), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  return (
    <form className="flex flex-col gap-2.5 border-t border-line pt-3" onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true); setErr("");
      const r = await act("message.send", { thread, side, text });
      if (r.error) setErr(r.error); else { setText(""); router.refresh(); }
      setBusy(false);
    }}>
      <div className="flex flex-wrap gap-2" aria-label="Quick replies">
        {quick.map((q) => <button key={q} type="button" className="btn2 btn-sm !h-auto py-1.5 text-left !font-medium" onClick={() => setText(q)}>{q}</button>)}
      </div>
      <label className="field">Your message<textarea rows={2} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <div className="flex flex-wrap items-center gap-3"><button type="submit" className="btn" disabled={busy || !text.trim()}>{busy ? "Sending" : "Send"}</button>{err ? <span className="err" role="alert">{err}</span> : null}</div>
    </form>
  );
}
