import type { Point, Series } from "./types";

export function total(points: Point[]): number {
  return points.reduce((sum, point) => sum + point.value, 0);
}

export function average(points: Point[]): number {
  return points.length ? total(points) / points.length : 0;
}

export function peak(points: Point[]): Point | null {
  return points.reduce<Point | null>((best, point) => (best && best.value >= point.value ? best : point), null);
}

export function change(points: Point[]): number {
  if (points.length < 2) return 0;
  const first = points[0].value;
  const last = points[points.length - 1].value;
  return first === 0 ? 0 : ((last - first) / first) * 100;
}

export function movingAverage(points: Point[], size: number): Point[] {
  return points.map((point, index) => {
    const window = points.slice(Math.max(0, index - size + 1), index + 1);
    return { label: point.label, value: average(window) };
  });
}

export function stack(series: Series[]): Point[] {
  const labels = series[0]?.points.map((point) => point.label) ?? [];
  return labels.map((label, index) => ({
    label,
    value: series.reduce((sum, item) => sum + (item.points[index]?.value ?? 0), 0),
  }));
}
