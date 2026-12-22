"use client";

import { useEffect, useState } from "react";

const FRAMES = [
  "Tides now cross the old design line several times a year.",
  "Pumping stations were sized for the earlier line.",
  "Drainage work moves forward two years.",
];

export default function Explainer() {
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(true);

  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => setFrame((f) => (f + 1) % FRAMES.length), 2500);
    return () => clearInterval(id);
  }, [playing]);

  return (
    <figure className="panel">
      <svg viewBox="0 0 600 160" role="img" aria-label={FRAMES[frame]} width="100%">
        <rect width="600" height="160" fill="#10283a" />
        <rect y={120 - frame * 28} width="600" height={40 + frame * 28} fill="#2f7fb5" />
        <line x1="0" x2="600" y1="90" y2="90" stroke="#fff" strokeDasharray="8 6" />
      </svg>
      <figcaption>{FRAMES[frame]}</figcaption>
      <button type="button" onClick={() => setPlaying((p) => !p)}>
        {playing ? "Pause" : "Play"}
      </button>
    </figure>
  );
}
