import { useRef, useState } from "react";
import { fromCsv, toCsv } from "./core/csv";
import { buildIndex, listedSteps } from "./core/engine";
import { sample, SAMPLE_SETTINGS } from "./core/sample";
import type { Dataset, Settings } from "./core/types";

export interface Desk {
  ds: Dataset;
  set: Settings;
}

const KEY = "casting-escape-desk";

/** Settings always have to name a defect and a station that exist in the records. */
export function fit(ds: Dataset, set: Settings): Settings {
  const modes = [...new Set(ds.causes.map((c) => c.mode))];
  const mode = modes.includes(set.mode) ? set.mode : modes[0];
  const next = { ...set, mode };
  const stations = [...buildIndex(ds, next).stations].sort((a, b) => b.bound - a.bound);
  const station = stations.some((s) => s.station === set.station) ? set.station : (stations[0]?.station ?? "");
  const steps = listedSteps(ds, mode);
  return { ...next, station, removed: mode === set.mode ? set.removed.filter((r) => steps.includes(r)) : [] };
}

function goodSettings(s: unknown): s is Settings {
  const x = s as Settings;
  const within = (n: unknown, lo: number, hi: number) => typeof n === "number" && n >= lo && n <= hi;
  return !!x && typeof x.mode === "string" && typeof x.station === "string" && Array.isArray(x.removed)
    && within(x.oneIn, 1, 100) && within(x.wrongCallPct, 1, 50) && within(x.hours, 0, 500) && within(x.hoursPerBlade, 0.05, 24);
}

const fresh = (): Desk => ({ ds: sample(), set: SAMPLE_SETTINGS });

function restore(): Desk {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    if (saved && goodSettings(saved.set)) {
      const { data } = fromCsv(saved.texts, false);
      if (data) return { ds: data, set: fit(data, saved.set) };
    }
  } catch {
    // A blocked or damaged store only costs the saved work, so start from the sample.
  }
  return fresh();
}

function save(d: Desk) {
  try {
    sessionStorage.setItem(KEY, JSON.stringify({ set: d.set, texts: toCsv(d.ds) }));
  } catch {
    // Same reason as above.
  }
}

export function useDesk() {
  const [past, setPast] = useState<Desk[]>(() => [restore()]);
  const [error, setError] = useState("");
  const now = past[past.length - 1];
  const lastField = useRef("");
  const push = (d: Desk, field: string) => {
    save(d);
    // Typing one number is one step for Undo, however many digits it has.
    const base = field && field === lastField.current ? past.slice(0, -1) : past;
    lastField.current = field;
    setPast([...base.slice(-30), d]);
    setError("");
  };
  return {
    now, error, setError,
    canUndo: past.length > 1,
    /** Runs a change. A refused change leaves the desk as it was and shows the reason. */
    act(change: (d: Desk) => Desk, field = ""): boolean {
      try {
        push(change(now), field);
        return true;
      } catch (e) {
        setError((e as Error).message);
        return false;
      }
    },
    undo() {
      lastField.current = "";
      save(past[past.length - 2]);
      setPast(past.slice(0, -1));
      setError("");
    },
    reset() {
      lastField.current = "";
      const d = fresh();
      save(d);
      setPast([d]);
      setError("");
    },
  };
}
