import { useCallback, useEffect, useState } from "react";
import { SAMPLE_CHANGES, SAMPLE_FILES, SAMPLE_NOW } from "./core/sample";
import type { Change, SiteFiles } from "./core/types";

export interface State {
  files: SiteFiles;
  changes: Change[];
  /** The commands each ticket arrived with, to put back after a correction. */
  originals: Record<string, string>;
  selected: string;
  now: string;
  accepted: Record<string, string[]>;
}

const KEY = "stage-safe-switch-changes:1";

export const sample = (): State => ({
  files: structuredClone(SAMPLE_FILES),
  changes: structuredClone(SAMPLE_CHANGES),
  originals: Object.fromEntries(SAMPLE_CHANGES.map((c) => [c.id, c.text])),
  selected: SAMPLE_CHANGES[0].id,
  now: SAMPLE_NOW,
  accepted: {},
});

export const own = (state: State): State => ({
  files: {
    configs: {},
    cabling: "# switch port, switch port\n",
    devices: "# device, switch, port, VLAN it needs, poe if powered by the switch\n",
    services: "# service, kind (audio, video, office), from, to (several with ;), Mbps\n",
    shoots: "# shoot, start, end, services it needs (several with ;)\n",
    admin: "",
  },
  changes: [{ id: "mine", title: "My change", ask: "", goal: "", text: "" }],
  originals: { mine: "" },
  selected: "mine",
  now: state.now,
  accepted: {},
});

function load(): State {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as State | null;
    if (saved && saved.files.configs && saved.changes.some((c) => c.id === saved.selected) && typeof saved.now === "string") return saved;
  } catch {
    // Storage is switched off or holds something old: the sample is always a good start.
  }
  return sample();
}

export function useStore() {
  const [state, setState] = useState(load);
  useEffect(() => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify(state));
    } catch {
      // Private mode or a full store: the page works, it only forgets on reload.
    }
  }, [state]);
  const update = useCallback((patch: Partial<State> | ((s: State) => State)) => setState((s) => (typeof patch === "function" ? patch(s) : { ...s, ...patch })), []);
  return [state, update] as const;
}
