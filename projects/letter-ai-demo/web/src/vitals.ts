export interface Vitals {
  lcp: number | null;
  cls: number;
  inp: number | null;
  supported: { lcp: boolean; cls: boolean; inp: boolean };
}

type Listener = (v: Vitals) => void;

const state: Vitals = { lcp: null, cls: 0, inp: null, supported: { lcp: false, cls: false, inp: false } };
const listeners = new Set<Listener>();
let started = false;

function emit() {
  listeners.forEach((l) => l({ ...state, supported: { ...state.supported } }));
}

function observe(type: string, cb: (entries: PerformanceEntryList) => void, opts: Record<string, unknown> = {}): boolean {
  try {
    if (typeof PerformanceObserver === "undefined" || !PerformanceObserver.supportedEntryTypes?.includes(type)) return false;
    new PerformanceObserver((list) => cb(list.getEntries())).observe({ type, buffered: true, ...opts } as PerformanceObserverInit);
    return true;
  } catch {
    return false;
  }
}

export function startVitals() {
  if (started) return;
  started = true;
  state.supported.lcp = observe("largest-contentful-paint", (es) => {
    const last = es[es.length - 1];
    if (last) state.lcp = last.startTime;
    emit();
  });
  state.supported.cls = observe("layout-shift", (es) => {
    for (const e of es as unknown as { value: number; hadRecentInput: boolean }[]) if (!e.hadRecentInput) state.cls += e.value;
    emit();
  });
  state.supported.inp = observe(
    "event",
    (es) => {
      for (const e of es) if (e.duration > (state.inp ?? 0)) state.inp = e.duration;
      emit();
    },
    { durationThreshold: 16 },
  );
}

export function subscribeVitals(l: Listener): () => void {
  listeners.add(l);
  l({ ...state, supported: { ...state.supported } });
  return () => listeners.delete(l);
}

export function rate(metric: "lcp" | "cls" | "inp", v: number): "good" | "needs improvement" | "poor" {
  const t = { lcp: [2500, 4000], cls: [0.1, 0.25], inp: [200, 500] }[metric];
  return v <= t[0] ? "good" : v <= t[1] ? "needs improvement" : "poor";
}
