import { useEffect, useRef, useState } from "react";
import { useAppDispatch, useAppSelector } from "../store";
import { ledger } from "../store/slices";

export function useCacheHit(r: { isSuccess: boolean; isFetching: boolean }) {
  const dispatch = useAppDispatch();
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      if (r.isSuccess && !r.isFetching) dispatch(ledger.actions.cacheHit());
    }
    // runs once per mount: a hit is a result that was already there when the screen opened
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}

export function useNow(intervalMs = 5000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(t);
  }, [intervalMs]);
  return now;
}

export function useSync(url: string) {
  return useAppSelector((s) => s.ledger.lastSync[url]);
}
