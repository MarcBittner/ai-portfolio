import { useCallback, useEffect, useState } from "react";
import { checkChapter, type Chapter } from "./core/contract";

export type Load =
  | { state: "loading" }
  | { state: "error"; message: string }
  | { state: "broken"; problems: string[] }
  | { state: "empty" }
  | { state: "ready"; chapter: Chapter };

export function useChapter(mode: string): [Load, () => void] {
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const abort = new AbortController();
    setLoad({ state: "loading" });
    fetch(`/api/partner/chapter?mode=${mode}`, { signal: abort.signal })
      .then(async (res) => {
        if (!res.ok) throw new Error(`The partner service answered ${res.status}.`);
        const result = checkChapter(await res.json());
        if (!result.ok) return setLoad({ state: "broken", problems: result.problems });
        setLoad(result.chapter.pages.length ? { state: "ready", chapter: result.chapter } : { state: "empty" });
      })
      .catch((e: Error) => {
        if (e.name !== "AbortError") setLoad({ state: "error", message: e.message });
      });
    return () => abort.abort();
  }, [mode, attempt]);
  return [load, useCallback(() => setAttempt((n) => n + 1), [])];
}
