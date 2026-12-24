"use client";

import type { Series } from "./types";

function toCsv(series: Series[]): string {
  const header = ["day", ...series.map((item) => item.name)].join(",");
  const labels = series[0]?.points.map((point) => point.label) ?? [];
  const lines = labels.map((label, index) =>
    [label, ...series.map((item) => String(item.points[index]?.value ?? ""))].join(","),
  );
  return [header, ...lines].join("\n");
}

export function ExportButton({ series }: { series: Series[] }) {
  function download() {
    const url = URL.createObjectURL(new Blob([toCsv(series)], { type: "text/csv" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "dashboard.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  return <button onClick={download}>Export CSV</button>;
}
