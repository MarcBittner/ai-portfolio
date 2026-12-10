import { AXES, COMMAND_DELAY, slew, wrap, type Axis } from "./analyze";
import type { Command, Entry } from "./log";

export const SCENARIOS = {
  "motor-derate": { title: "Climb that falls short", blurb: "The motor overheats part way up a climb.", axis: "alt" as Axis | null, onset: 215 },
  "lost-command": { title: "Command that never arrived", blurb: "The radio link fades just as the operator orders a turn.", axis: "heading" as Axis | null, onset: 302 },
  "ice-build-up": { title: "Slow loss of airspeed", blurb: "Airspeed sags with no command and no fault until late.", axis: "speed" as Axis | null, onset: 380 },
  nominal: { title: "Clean flight", blurb: "Same commands, nothing wrong, a few noisy samples.", axis: null as Axis | null, onset: 0 },
};
export type Scenario = keyof typeof SCENARIOS;
export const DURATION = 540;

function random(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Synthetic flight for a fictional long-endurance aircraft. Same seed, same log. */
export function simulate(scenario: Scenario, seed = 7): Entry[] {
  const rnd = random(seed * 31 + Object.keys(SCENARIOS).indexOf(scenario));
  const jitter = (n: number) => (rnd() - 0.5) * 2 * n;
  const shift = Math.round(jitter(8));
  const commands: Command[] = [
    { t: 60 + shift, kind: "command", id: "C1", name: "SET_SPEED", value: 24 },
    { t: 150 + shift, kind: "command", id: "C2", name: "SET_ALT", value: 620 },
    { t: 300 + shift, kind: "command", id: "C3", name: "SET_HEADING", value: 180 },
    { t: 450 + shift, kind: "command", id: "C4", name: "SET_SPEED", value: 21 },
  ];
  const onset = SCENARIOS[scenario].onset + shift;
  const entries: Entry[] = [];
  const actual = { alt: 400, speed: 21, heading: 90 };
  const target = { ...actual };
  const spikes = new Set([35, 118, 262, 505].map((t) => t + Math.round(jitter(10))));
  let motorTemp = 62, rssi = -62, faults = 0, ice = 0;
  const fault = (t: number, code: string, text: string) => entries.push({ t, kind: "fault", id: `F${++faults}`, code, text });

  for (let t = 0; t <= DURATION; t++) {
    const broken = scenario !== "nominal" && t >= onset;
    for (const c of commands) {
      if (c.t === t) {
        entries.push(c);
        if (!(scenario === "lost-command" && c.id === "C3")) entries.push({ t: t + 1, kind: "ack", id: `A-${c.id}`, of: c.id });
      }
      if (c.t + COMMAND_DELAY === t && !(scenario === "lost-command" && c.id === "C3")) {
        const axis = (Object.keys(AXES) as Axis[]).find((k) => AXES[k].command === c.name)!;
        target[axis] = c.value;
      }
    }
    for (const axis of Object.keys(AXES) as Axis[]) {
      let rate = AXES[axis].rate;
      if (axis === "alt" && scenario === "motor-derate" && broken) rate = 0.5;
      actual[axis] = slew(actual[axis], target[axis], rate, axis === "heading");
    }
    if (scenario === "ice-build-up" && broken) ice = Math.min(7, ice + 0.12);

    const climbing = Math.abs(target.alt - actual.alt) > 5;
    motorTemp += ((climbing ? 78 : 62) + (scenario === "motor-derate" && t >= onset - 40 && climbing ? 34 : 0) - motorTemp) * 0.04;
    rssi = scenario === "lost-command" && t >= onset - 25 && t < onset + 70 ? -104 : -62;

    if (scenario === "motor-derate") {
      if (t === onset - 12) fault(t, "MOTOR_TEMP_HIGH", "motor temperature above caution limit");
      if (t === onset) fault(t, "THROTTLE_DERATE", "controller limited throttle to protect the motor");
    }
    if (scenario === "lost-command") {
      if (t === onset - 18) fault(t, "LINK_DEGRADED", "command link signal below margin");
      if (t === onset + 70) fault(t, "LINK_RESTORED", "command link signal recovered");
    }
    if (scenario === "ice-build-up" && t === onset + 55) fault(t, "AIRSPEED_LOW", "airspeed below commanded value");

    const spike = spikes.has(t) ? 1 : 0;
    entries.push({
      t, kind: "telemetry",
      alt: +(actual.alt + jitter(2.5) + spike * 38).toFixed(1),
      speed: +(actual.speed - ice + jitter(0.5)).toFixed(2),
      heading: +(((actual.heading + wrap(jitter(2))) % 360 + 360) % 360).toFixed(1),
      motorTemp: +(motorTemp + jitter(0.8)).toFixed(1),
      rssi: +(rssi + jitter(3)).toFixed(0),
    });
  }
  return entries.sort((a, b) => a.t - b.t);
}

export const toJsonl = (entries: Entry[]) => entries.map((e) => JSON.stringify(e)).join("\n");
