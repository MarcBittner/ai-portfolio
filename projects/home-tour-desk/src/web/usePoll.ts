import { useEffect, useState } from "react";
import { api } from "./api";

export function usePoll<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let current = true;
    const load = () => api<T>(path).then((r) => current && setData(r.data));
    void load();
    const timer = setInterval(load, 2000);
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [path, tick]);
  return { data, reload: () => setTick((t) => t + 1) };
}
