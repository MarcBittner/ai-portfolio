"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";

export function Act({ url, body, label, busy, className, confirmText }: { url: string; body?: unknown; label: string; busy?: string; className?: string; confirmText?: string }) {
  const router = useRouter();
  const [state, setState] = useState<"idle" | "busy">("idle");
  const [err, setErr] = useState("");
  return (
    <span className="act">
      <button
        type="button"
        className={className}
        disabled={state === "busy"}
        onClick={async () => {
          if (confirmText && !window.confirm(confirmText)) return;
          setState("busy");
          setErr("");
          try {
            const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body ?? {}) });
            if (!r.ok) setErr((await r.json().catch(() => ({}))).error ?? "request failed");
            else router.refresh();
          } catch {
            setErr("network error");
          }
          setState("idle");
        }}
      >
        {state === "busy" ? (busy ?? "Working") : label}
      </button>
      {err ? <span className="err">{err}</span> : null}
    </span>
  );
}
