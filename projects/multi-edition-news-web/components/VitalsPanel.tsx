"use client";

import { useReportWebVitals } from "next/web-vitals";
import { useCallback, useState } from "react";

const BUDGET: Record<string, { limit: number; unit: string }> = {
  TTFB: { limit: 800, unit: "ms" },
  FCP: { limit: 1800, unit: "ms" },
  LCP: { limit: 2500, unit: "ms" },
  INP: { limit: 200, unit: "ms" },
  CLS: { limit: 0.1, unit: "" },
};

export default function VitalsPanel() {
  const [values, setValues] = useState<Record<string, number>>({});
  const report = useCallback((m: { name: string; value: number }) => {
    if (m.name in BUDGET) setValues((v) => ({ ...v, [m.name]: m.value }));
  }, []);
  useReportWebVitals(report);

  return (
    <aside className="vitals" aria-label="Core Web Vitals for this visit">
      <strong>Web Vitals, this visit:</strong>
      {Object.entries(BUDGET).map(([name, { limit, unit }]) => {
        const v = values[name];
        return (
          <span key={name}>
            {name}{" "}
            {v === undefined
              ? "waiting"
              : `${unit ? Math.round(v) + " " + unit : v.toFixed(3)} (${v <= limit ? "within" : "over"} budget)`}
          </span>
        );
      })}
    </aside>
  );
}
