import type { Channel } from "./signal";

export interface Mark { t: number; label: string }
export interface Line { t: number; level: "info" | "warn" | "error"; text: string }
export interface Run { id: string; label: string; channels: Channel[]; marks: Mark[]; log: Line[] }
export interface Dataset { id: SetId; label: string; end: number; runs: Run[]; panels: string[][] }
export const SETS = ["firing", "pulse", "history", "array"] as const;
export type SetId = (typeof SETS)[number];

function noise(seed: number) {
  let s = seed >>> 0 || 1;
  return () => {
    s ^= s << 13;
    s ^= s >>> 17;
    s ^= s << 5;
    return ((s >>> 0) / 4294967296) * 2 - 1;
  };
}

function channel(id: string, name: string, unit: string, dt: number, end: number, seed: number, f: (t: number, r: () => number) => number): Channel {
  const n = Math.round(end / dt) + 1, values = new Float32Array(n), r = noise(seed);
  for (let i = 0; i < n; i++) values[i] = f(i * dt, r);
  return { id, name, unit, dt, values };
}

const ramp = (t: number, at: number, rise: number) => (t < at ? 0 : 1 - Math.exp(-(t - at) / rise));
const pulse = (t: number, on: number, off: number, rise: number) => ramp(t, on, rise) * (1 - ramp(t, off, rise));

function firing(id: string, label: string, seed: number, opts: { cmd: number; lag: number; buzz: number; heat: number }): Run {
  const end = 30, dt = 0.001, { cmd, lag, buzz, heat } = opts;
  const open = cmd + lag, ignite = open + 0.6, stop = cmd + 18;
  const valve = (t: number) => pulse(t, open, stop + lag, 0.05);
  const burn = (t: number) => pulse(t, ignite, stop, 0.25);
  const wobble = (t: number) => (t > ignite + 7 && t < ignite + 9.5 ? buzz * Math.sin(2 * Math.PI * 37 * t) : 0);
  const make = (i: number, cid: string, name: string, unit: string, f: (t: number, r: () => number) => number) => channel(cid, name, unit, dt, end, seed * 31 + i, f);
  return {
    id, label,
    channels: [
      make(1, "valve_cmd", "Valve command", "on", (t) => (t >= cmd && t < stop ? 1 : 0)),
      make(2, "valve_pos", "Valve position", "open", (t, r) => valve(t) + r() * 0.004),
      make(3, "p_tank", "Tank pressure", "bar", (t, r) => 42 - (t > open && t < stop ? (t - open) * 0.22 : t >= stop ? (stop - open) * 0.22 : 0) + r() * 0.08),
      make(4, "p_inlet", "Injector inlet pressure", "bar", (t, r) => 1 + 31 * valve(t) - 2 * burn(t) + wobble(t) * 0.6 + r() * 0.25),
      make(5, "p_chamber", "Chamber pressure", "bar", (t, r) => 1 + 19 * burn(t) + wobble(t) * 2.2 + r() * 0.2 + r() * burn(t) * 0.35),
      make(6, "flow", "Propellant flow", "kg/s", (t, r) => 2.4 * valve(t) + wobble(t) * 0.09 + r() * 0.015),
      make(7, "thrust", "Thrust", "kN", (t, r) => 6.8 * burn(t) + wobble(t) * 0.5 + r() * 0.05),
      make(8, "t_wall", "Wall temperature", "°C", (t, r) => 21 + heat * (t < ignite ? 0 : t < stop ? 1 - Math.exp(-(t - ignite) / 9) : (1 - Math.exp(-(stop - ignite) / 9)) * Math.exp(-(t - stop) / 25)) + r() * 0.6),
      make(9, "vib", "Vibration", "g", (t, r) => r() * (0.15 + 1.8 * burn(t)) + wobble(t) * 2.5),
    ],
    marks: [
      { t: 1, label: "Armed" },
      { t: cmd, label: "Valve command" },
      { t: ignite, label: "Ignition" },
      { t: stop, label: "Shutdown command" },
    ],
    log: [
      { t: 0.2, level: "info", text: "Sequencer started, all channels recording" },
      { t: 1, level: "info", text: "Stand armed" },
      { t: cmd, level: "info", text: "Main valve commanded open" },
      ...(lag > 0.1 ? [{ t: cmd + 0.15, level: "warn" as const, text: "Valve position not moving 150 ms after command" }] : []),
      { t: open, level: "info", text: "Valve moving" },
      { t: ignite, level: "info", text: "Chamber pressure rise detected" },
      ...(buzz ? [{ t: ignite + 7.1, level: "error" as const, text: "Vibration above watch level on chamber mount" }] : []),
      { t: stop, level: "info", text: "Shutdown commanded" },
      { t: stop + 2, level: "info", text: "Purge complete" },
    ],
  };
}

function pulseCapture(): Dataset {
  const dt = 1e-9, end = 20e-6;
  const edge = (t: number, at: number) => ramp(t, at, 12e-9);
  const run: Run = {
    id: "cap-1", label: "Igniter drive capture",
    channels: [
      channel("v_drive", "Drive voltage", "V", dt, end, 5, (t, r) => 24 * (edge(t, 4e-6) - edge(t, 14e-6)) + (t > 4e-6 ? 7 * Math.exp(-(t - 4e-6) / 4e-7) * Math.sin(2 * Math.PI * 9e6 * (t - 4e-6)) : 0) + r() * 0.2),
      channel("i_coil", "Coil current", "A", dt, end, 6, (t, r) => 3 * pulse(t, 4e-6, 14e-6, 1.5e-6) + r() * 0.03 + (Math.abs(t - 11.2e-6) < 3e-9 ? 2.2 : 0)),
    ],
    marks: [{ t: 4e-6, label: "Rising edge" }, { t: 11.2e-6, label: "6 ns current spike" }, { t: 14e-6, label: "Falling edge" }],
    log: [{ t: 0, level: "info", text: "Scope armed at 1 GS/s" }, { t: 4e-6, level: "info", text: "Trigger on rising edge" }],
  };
  return { id: "pulse", label: "Pulse capture: 20 µs at 1 ns", end, runs: [run], panels: [["v_drive"], ["i_coil"]] };
}

function history(): Dataset {
  const dt = 3600, end = 3 * 31_557_600, day = 86_400;
  const run: Run = {
    id: "hist", label: "Stand history",
    channels: [
      channel("ambient", "Ambient temperature", "°C", dt, end, 7, (t, r) => 16 - 9 * Math.cos((2 * Math.PI * t) / 31_557_600) + 5 * Math.sin((2 * Math.PI * t) / day) + r() * 1.5),
      channel("seal_leak", "Valve seal leak rate", "sccm", dt, end, 8, (t, r) => (t < 500 * day ? 1 + t / (250 * day) : t < 820 * day ? 1 + (t - 500 * day) / (110 * day) : 1 + (t - 820 * day) / (60 * day)) + r() * 0.15),
    ],
    marks: [{ t: 500 * day, label: "Seal replaced" }, { t: 820 * day, label: "Seal replaced again" }],
    log: [{ t: 500 * day, level: "info", text: "Maintenance: main valve seal replaced" }, { t: 820 * day, level: "warn", text: "Maintenance: seal replaced, new supplier lot" }],
  };
  return { id: "history", label: "Stand history: 3 years, hourly", end, runs: [run], panels: [["seal_leak"], ["ambient"]] };
}

function strainArray(): Dataset {
  const dt = 0.01, end = 30;
  const channels = Array.from({ length: 2000 }, (_, k) => {
    const gain = 1 + ((k * 7919) % 101) / 500, phase = (k % 97) / 15;
    return channel(`sg_${String(k + 1).padStart(4, "0")}`, `Strain gauge ${k + 1}`, "µε", dt, end, 1000 + k,
      (t, r) => 420 * gain * pulse(t, 3.7, 20, 0.3) + 9 * Math.sin(3 * t + phase) + r() * 7 + (k === 1336 && t > 14.2 && t < 14.6 ? 380 : 0));
  });
  return {
    id: "array", label: "Strain array: 2,000 channels", end,
    runs: [{ id: "arr", label: "Proof load", channels, marks: [{ t: 3.7, label: "Load on" }, { t: 20, label: "Load off" }], log: [{ t: 3.7, level: "info", text: "Load applied" }, { t: 20, level: "info", text: "Load removed" }] }],
    panels: [["*"]],
  };
}

function firings(): Dataset {
  return {
    id: "firing", label: "Hot fire: 30 s at 1 kHz", end: 30,
    runs: [
      firing("r15", "Run 15 (today)", 15, { cmd: 3, lag: 0.34, buzz: 1.4, heat: 410 }),
      firing("r14", "Run 14 (reference)", 14, { cmd: 2.4, lag: 0.04, buzz: 0, heat: 385 }),
    ],
    panels: [["p_chamber"], ["valve_cmd", "valve_pos"], ["vib"]],
  };
}

const cache = new Map<SetId, Dataset>();
export function dataset(id: SetId): Dataset {
  let d = cache.get(id);
  if (!d) {
    d = { firing: firings, pulse: pulseCapture, history, array: strainArray }[id]();
    cache.set(id, d);
  }
  return d;
}
