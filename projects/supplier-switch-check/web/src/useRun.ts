import { useEffect, useRef, useState } from "react";
import { call, type Run } from "./api";

const EVERY_MS = 200;

/** Follows one run until it ends. The run before stays on screen until the next answers, except after a reset, which deleted it. */
export function useRun(id: string | null, resets: number, onError: (e: Error) => void): Run | null {
  const [seen, setSeen] = useState<{ run: Run; resets: number } | null>(null);
  const report = useRef(onError);
  report.current = onError;
  useEffect(() => {
    if (!id) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let left = false;
    const look = async () => {
      try {
        const r = await call<Run>(`/api/runs/${id}`);
        if (left) return;
        setSeen({ run: r, resets });
        if (r.state === "running" || r.state === "waiting") timer = setTimeout(look, EVERY_MS);
      } catch (e) { if (!left) report.current(e as Error); }
    };
    void look();
    return () => { left = true; clearTimeout(timer); };
  }, [id, resets]);
  return seen?.resets === resets ? seen.run : null;
}
