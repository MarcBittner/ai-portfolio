import { useState } from "react";
import type { Kind } from "@/lib/engine/types";
import { call } from "./api";

export function Loading({ error }: { error: string }) {
  return error ? <div className="card"><span className="err">{error}</span></div> : <p className="muted" role="status">loading…</p>;
}

export function Stat({ n, label, cls }: { n: number | string; label: string; cls?: string }) {
  return <div className="stat"><b className={cls}>{n}</b>{label}</div>;
}

export function Reset({ kind, done }: { kind: Kind; done: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const reset = async () => {
    setBusy(true);
    setErr("");
    try {
      await call(kind, "/api/reset", {});
      done();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "failed");
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <button type="button" className="sec" disabled={busy} onClick={reset}>Reset reviewer decisions</button>
      {err ? <span className="err"> {err}</span> : null}
    </>
  );
}
