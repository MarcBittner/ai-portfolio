"use client";

import { useMemo, useState } from "react";
import { BarChart } from "./BarChart";
import { ExportButton } from "./ExportButton";
import { FilterBar } from "./FilterBar";
import { GroomerTable } from "./GroomerTable";
import { HeatMap } from "./HeatMap";
import { LineChart } from "./LineChart";
import { SummaryRow } from "./SummaryRow";
import { bookings, noShows, revenue } from "./sample-data";
import type { Filter, Series } from "./types";

const initial: Filter = { range: "week", groomer: null, species: ["dog"] };

function applyFilter(series: Series, filter: Filter): Series {
  const scale = filter.range === "day" ? 1 / 7 : filter.range === "month" ? 4.3 : 1;
  return {
    ...series,
    points: series.points.map((point) => ({ ...point, value: Math.round(point.value * scale) })),
  };
}

export function DashboardV1() {
  const [filter, setFilter] = useState<Filter>(initial);
  const [view, setView] = useState<"bars" | "lines">("bars");
  const series = useMemo(() => [revenue, bookings, noShows].map((item) => applyFilter(item, filter)), [filter]);

  return (
    <div className="dashboard-v1">
      <header>
        <h1>Dashboard</h1>
        <ExportButton series={series} />
      </header>
      <FilterBar filter={filter} onChange={setFilter} />
      <SummaryRow series={series} />
      <div role="tablist">
        <button role="tab" aria-selected={view === "bars"} onClick={() => setView("bars")}>
          Bars
        </button>
        <button role="tab" aria-selected={view === "lines"} onClick={() => setView("lines")}>
          Lines
        </button>
      </div>
      {series.map((item) =>
        view === "bars" ? <BarChart key={item.name} series={item} /> : <LineChart key={item.name} series={item} />,
      )}
      <GroomerTable />
      <HeatMap />
    </div>
  );
}
