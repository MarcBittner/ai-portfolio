import { useEffect, useMemo, useRef, useState } from "react";
import type { Finding } from "../src/types";

export type Frame = { width: number; height: number; rgb: string };

const LENS = 240;
const SIZE = 150;

type Props = { frame: Frame; findings: Finding[]; lengthM: number; active: string };

/** The unrolled wall with annotation boxes, and a down-the-pipe camera view of the same pixels. */
export function PipeViewer({ frame, findings, lengthM, active }: Props) {
  const wall = useRef<HTMLCanvasElement>(null);
  const lens = useRef<HTMLCanvasElement>(null);
  const [pos, setPos] = useState(0);
  const [playing, setPlaying] = useState(false);
  const pixels = useMemo(() => Uint8Array.from(atob(frame.rgb), (c) => c.charCodeAt(0)), [frame]);
  const end = frame.width - LENS;

  useEffect(() => setPos(0), [frame]);

  useEffect(() => {
    const f = findings.find((x) => x.id === active);
    if (f) setPos(Math.max(0, Math.min(end, f.x - 20)));
  }, [active]);

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => setPos((p) => (p >= end ? 0 : p + 4)), 60);
    return () => clearInterval(timer);
  }, [playing, end]);

  useEffect(() => {
    const g = wall.current!.getContext("2d")!;
    const img = g.createImageData(frame.width, frame.height);
    for (let i = 0; i < frame.width * frame.height; i++) img.data.set([pixels[i * 3], pixels[i * 3 + 1], pixels[i * 3 + 2], 255], i * 4);
    g.putImageData(img, 0, 0);
    for (const f of findings) {
      if (f.status === "rejected") continue;
      g.strokeStyle = f.status === "unreviewed" ? "#ffd400" : "#2bff88";
      g.lineWidth = f.id === active ? 4 : 2;
      g.strokeRect(f.x, Math.max(1, f.y), f.w, Math.min(f.h, frame.height - 2));
    }
    g.strokeStyle = "#ffffff";
    g.lineWidth = 1;
    g.setLineDash([5, 4]);
    g.strokeRect(pos, 0, LENS, frame.height);
    g.setLineDash([]);

    const v = lens.current!.getContext("2d")!;
    const out = v.createImageData(SIZE, SIZE);
    for (let y = 0; y < SIZE; y++)
      for (let x = 0; x < SIZE; x++) {
        const dx = x - SIZE / 2;
        const dy = y - SIZE / 2;
        const radius = Math.hypot(dx, dy) / (SIZE / 2);
        if (radius > 1 || radius < 0.16) {
          out.data.set([10, 10, 10, 255], (y * SIZE + x) * 4);
          continue;
        }
        const depth = (0.16 / radius - 0.16) / 0.84;
        const sx = Math.min(frame.width - 1, Math.floor(pos + depth * (LENS - 1)));
        const sy = Math.floor(((Math.atan2(dx, -dy) + Math.PI * 2) % (Math.PI * 2)) / (Math.PI * 2) * frame.height) % frame.height;
        const i = (sy * frame.width + sx) * 3;
        const light = 0.25 + 0.9 * radius;
        out.data.set([pixels[i] * light, pixels[i + 1] * light, pixels[i + 2] * light, 255], (y * SIZE + x) * 4);
      }
    v.putImageData(out, 0, 0);
  }, [pixels, frame, findings, active, pos]);

  return (
    <div>
      <div className="views">
        <canvas ref={lens} width={SIZE} height={SIZE} aria-label="Camera view down the pipe" />
        <div>
          <div className="row">
            <button onClick={() => setPlaying(!playing)}>{playing ? "Pause" : "Play footage"}</button>
            <input aria-label="Position in the pipe" type="range" min={0} max={end} value={pos} onChange={(e) => setPos(Number(e.target.value))} style={{ flex: 1 }} />
          </div>
          <p className="mute">Camera at {Math.round((pos / frame.width) * lengthM)} m of {lengthM} m. Below: the whole wall unrolled. Yellow boxes await review, green are confirmed.</p>
        </div>
      </div>
      <canvas ref={wall} width={frame.width} height={frame.height} aria-label="Unrolled pipe wall with defect boxes" />
    </div>
  );
}
