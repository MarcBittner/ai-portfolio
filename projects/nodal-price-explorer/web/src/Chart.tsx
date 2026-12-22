import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import type { Series } from "./api";
import { clock, money } from "./format";

echarts.use([BarChart, LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);

export default function Chart({ series }: { series: Series }) {
  const el = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts>();
  useEffect(() => {
    chart.current = echarts.init(el.current!);
    const watch = new ResizeObserver(() => chart.current?.resize());
    watch.observe(el.current!);
    return () => {
      watch.disconnect();
      chart.current?.dispose();
    };
  }, []);
  useEffect(() => {
    const p = series.points;
    chart.current?.setOption({
      animation: false,
      grid: { left: 48, right: 8, top: 36, bottom: 28 },
      legend: { top: 0, itemWidth: 14 },
      tooltip: { trigger: "axis", confine: true, valueFormatter: (v: unknown) => money(v as number) },
      xAxis: { type: "category", data: p.map((x) => clock(x.ts)), axisLabel: { hideOverlap: true } },
      yAxis: { type: "value", axisLabel: { formatter: "${value}" } },
      series: [
        { name: "Real-time", type: "line", showSymbol: false, color: "#dc2626", data: p.map((x) => x.lmp) },
        { name: "Day-ahead", type: "line", step: "end", showSymbol: false, color: "#2563eb", data: p.map((x) => x.day_ahead) },
        { name: "Congestion part", type: "bar", color: "#f59e0b", data: p.map((x) => x.congestion) },
      ],
    });
  }, [series]);
  return <div ref={el} className="chart" role="img" aria-label={`Price history for ${series.code}`} />;
}
