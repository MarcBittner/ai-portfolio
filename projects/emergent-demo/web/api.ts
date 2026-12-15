import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { generateApps } from "./core/apps";
import { useWorkbench } from "./store";

export function useApps() {
  return useQuery({ queryKey: ["apps"], queryFn: async () => generateApps(5000), staleTime: Infinity });
}

export function useBudgetMeasurement() {
  const setMetrics = useWorkbench((s) => s.setMetrics);
  const q = useQuery({
    queryKey: ["budget"],
    queryFn: async () => {
      const res = await fetch("/api/budget");
      if (!res.ok) throw new Error(`budget ${res.status}`);
      return (await res.json()) as { jsGzipBytes: number | null };
    },
    retry: false,
    staleTime: Infinity,
  });
  useEffect(() => {
    if (q.data?.jsGzipBytes != null) setMetrics({ jsGzipBytes: q.data.jsGzipBytes });
  }, [q.data, setMetrics]);
}
