"use client";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

export async function act(op: string, input: Record<string, unknown> = {}): Promise<{ ok?: boolean; result?: unknown; error?: string }> {
  const r = await fetch("/api/act", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ op, input }) });
  return r.json().catch(() => ({ error: "That did not work. Please try again." }));
}
/** A button that does one thing. New actions pass `op` and `input` (lib/ops); `url` and `body` serve the older routes. */
export function Act({ op, input, url, body, label, busy, done, className = "btn2 btn-sm", then, disabled }: { op?: string; input?: Record<string, unknown>; url?: string; body?: unknown; label: ReactNode; busy?: string; done?: string; className?: string; then?: string; disabled?: boolean }) {
  const router = useRouter();
  const [state, setState] = useState<"idle" | "busy" | "done">("idle");
  const [err, setErr] = useState("");
  return (
    <span className="act">
      <button type="button" className={className} disabled={disabled || state === "busy"} onClick={async () => {
        setState("busy"); setErr("");
        try {
          const d = op ? await act(op, input) : await fetch(url!, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body ?? {}) }).then(async (r) => (r.ok ? { ok: true, error: undefined } : { error: (await r.json().catch(() => ({}))).error ?? "That did not work." }));
          if (d.error) { setErr(d.error); setState("idle"); return; }
          if (then) router.push(then); else router.refresh();
          setState(done ? "done" : "idle");
        } catch { setErr("No connection. Please try again."); setState("idle"); }
      }}>{state === "busy" ? (busy ?? "Working") : state === "done" ? done : label}</button>
      <span aria-live="polite">{err ? <span className="err">{err}</span> : null}</span>
    </span>
  );
}
