import { useEffect, useState } from "react";
import type { Kind } from "@/lib/engine/types";

export async function call<T>(kind: Kind, path: string, body?: unknown): Promise<T> {
  const r = await fetch(`${path}?d=${kind}`, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.detail ?? `${path} ${r.status}`);
  return d as T;
}

export function useLoad<T>(load: () => Promise<T>, deps: unknown[]): { data: T | null; error: string; reload: () => void } {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    setData(null);
    setError("");
    load().then((d) => live && setData(d)).catch((e) => live && setError(e instanceof Error ? e.message : "failed"));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, n]);
  return { data, error, reload: () => setN((x) => x + 1) };
}
