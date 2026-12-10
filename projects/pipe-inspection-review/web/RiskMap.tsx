import { useEffect, useRef } from "react";
import type { Point, SegmentView } from "../src/types";

const W = 900;
const H = 660;
const COLOURS = { high: "#c62828", medium: "#e69500", low: "#3a8f3d", none: "#8a99a3" };

type Props = { segments: SegmentView[]; matched: string[]; creek: Point[]; school: Point; selected: string; onSelect: (id: string) => void };

const flip = (p: Point) => ({ x: p.x, y: H - p.y });

function distance(p: Point, a: Point, b: Point) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const t = Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy)));
  return Math.hypot(p.x - a.x - t * dx, p.y - a.y - t * dy);
}

export function RiskMap({ segments, matched, creek, school, selected, onSelect }: Props) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const g = ref.current!.getContext("2d")!;
    g.clearRect(0, 0, W, H);
    g.lineCap = "round";
    const line = (points: Point[], colour: string, width: number) => {
      g.strokeStyle = colour;
      g.lineWidth = width;
      g.beginPath();
      points.map(flip).forEach((p, i) => (i ? g.lineTo(p.x, p.y) : g.moveTo(p.x, p.y)));
      g.stroke();
    };
    line(creek, "#9cc8e8", 22);
    for (const s of segments) {
      const hit = matched.includes(s.id);
      if (s.id === selected) line([s.from, s.to], "#17222b", 20);
      g.globalAlpha = hit ? 1 : 0.18;
      line([s.from, s.to], COLOURS[s.risk.band], hit ? 10 : 6);
      g.globalAlpha = 1;
      const mid = flip({ x: (s.from.x + s.to.x) / 2, y: (s.from.y + s.to.y) / 2 });
      g.fillStyle = hit ? "#17222b" : "#9aa7af";
      g.font = "18px system-ui";
      g.fillText(s.id, mid.x - 18, mid.y - 12);
    }
    const sc = flip(school);
    g.fillStyle = "#4527a0";
    g.fillRect(sc.x - 11, sc.y - 11, 22, 22);
    g.font = "bold 19px system-ui";
    g.fillText("School", sc.x + 16, sc.y + 6);
    g.fillStyle = "#1b6597";
    g.fillText("Creek", 300, H - 150);
  }, [segments, matched, creek, school, selected]);

  const click = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const p = { x: ((e.clientX - box.left) / box.width) * W, y: H - ((e.clientY - box.top) / box.height) * H };
    const nearest = segments.map((s) => ({ id: s.id, d: distance(p, s.from, s.to) })).sort((a, b) => a.d - b.d)[0];
    if (nearest && nearest.d < 40) onSelect(nearest.id);
  };

  return <canvas ref={ref} width={W} height={H} className="map" onClick={click} aria-label="Map of sewer pipes coloured by risk" />;
}
