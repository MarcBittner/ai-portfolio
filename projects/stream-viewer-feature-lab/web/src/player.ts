export interface Rung {
  label: string;
  kbps: number;
  height: number;
}

export const LADDER: Rung[] = [
  { label: "240p", kbps: 400, height: 240 },
  { label: "360p", kbps: 800, height: 360 },
  { label: "720p", kbps: 2500, height: 720 },
  { label: "1080p", kbps: 5000, height: 1080 },
];

export type Profile = "good" | "congested" | "flaky" | "offline";

export const LOW_BUFFER = 4;
export const UP_BUFFER = 8;
export const RESUME_BUFFER = 2;
export const MAX_BUFFER = 30;

export function bandwidthAt(profile: Profile, tick: number): number {
  const wobble = ((tick * 37) % 11) / 11;
  switch (profile) {
    case "good":
      return Math.round(6000 + wobble * 1500);
    case "congested":
      return Math.round(700 + wobble * 400);
    case "flaky":
      return Math.floor(tick / 10) % 2 === 0 ? 6000 : 500;
    case "offline":
      return 0;
  }
}

export function estimate(samples: number[]): number {
  const recent = samples.slice(-4);
  if (recent.length === 0) return 0;
  const avg = recent.reduce((a, b) => a + b, 0) / recent.length;
  return Math.min(avg, Math.min(...recent) * 1.5);
}

export function chooseRung(samples: number[], bufferSec: number, current: number): number {
  const safe = estimate(samples) * 0.8;
  let best = 0;
  LADDER.forEach((r, i) => {
    if (r.kbps <= safe) best = i;
  });
  if (bufferSec < LOW_BUFFER && best >= current) return Math.max(0, current - 1);
  if (best > current) return bufferSec >= UP_BUFFER ? current + 1 : current;
  return best;
}

export interface PlayerState {
  playing: boolean;
  auto: boolean;
  manual: number;
  rung: number;
  buffer: number;
  samples: number[];
  stalls: number;
  stalled: boolean;
  tick: number;
}

export function initialState(): PlayerState {
  return { playing: true, auto: true, manual: 2, rung: 0, buffer: 6, samples: [], stalls: 0, stalled: false, tick: 0 };
}

export function stepPlayer(s: PlayerState, bandwidthKbps: number, dt = 1): PlayerState {
  const samples = [...s.samples, bandwidthKbps].slice(-8);
  const rung = s.auto ? chooseRung(samples, s.buffer, s.rung) : s.manual;
  const rate = LADDER[rung]?.kbps ?? 400;
  let buffer = s.buffer + dt * (bandwidthKbps / rate);
  if (s.playing && !s.stalled) buffer -= dt;
  buffer = Math.min(MAX_BUFFER, Math.max(0, buffer));
  let stalled = s.stalled;
  let stalls = s.stalls;
  if (s.playing && !stalled && buffer <= 0) {
    stalled = true;
    stalls += 1;
  } else if (stalled && buffer >= RESUME_BUFFER) {
    stalled = false;
  }
  if (!s.playing) stalled = false;
  return { ...s, samples, rung, buffer, stalled, stalls, tick: s.tick + 1 };
}

export function run(profile: Profile, ticks: number, from: PlayerState = initialState()): PlayerState {
  let s = from;
  for (let i = 0; i < ticks; i++) s = stepPlayer(s, bandwidthAt(profile, s.tick));
  return s;
}
