import { useCallback, useEffect, useState } from "react";
import type { State } from "./types";

export function useFleet() {
  const [state, setState] = useState<State | null>(null);
  const [away, setAway] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await fetch("/api/state");
      if (!res.ok) throw new Error(String(res.status));
      setState((await res.json()) as State);
      setAway(false);
    } catch {
      setAway(true);
    }
  }, []);

  useEffect(() => {
    let stop = false;
    let timer = 0;
    const tick = async () => {
      if (!document.hidden) await load();
      if (!stop) timer = window.setTimeout(tick, 1000);
    };
    void tick();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [load]);

  const act = useCallback(
    async (call: string, body: Record<string, string> = {}) => {
      setBusy(true);
      setError("");
      try {
        const res = await fetch(`/api/${call}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        if (!res.ok) {
          const answer = (await res.json().catch(() => ({}))) as { error?: string };
          setError(answer.error ?? `The server answered ${res.status}.`);
        }
      } catch {
        setError("The server did not answer.");
      }
      await load();
      setBusy(false);
    },
    [load],
  );

  return { state, away, error, busy, act, clearError: () => setError("") };
}

export type Act = ReturnType<typeof useFleet>["act"];
