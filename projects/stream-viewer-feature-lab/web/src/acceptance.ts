import { LADDER, run, stepPlayer, initialState, bandwidthAt } from "./player";

export interface CheckResult {
  id: string;
  pass: boolean;
  detail: string;
}

type Check = () => Omit<CheckResult, "id">;

const checks: Record<string, Check> = {
  "C-PLAY-1": () => {
    const s = run("good", 90);
    const label = LADDER[s.rung]?.label ?? "?";
    return { pass: s.stalls === 0 && s.rung >= 2, detail: `90 s on a good connection: ${label}, ${s.stalls} stalls, buffer ${s.buffer.toFixed(0)} s` };
  },
  "C-PLAY-2": () => {
    let s = initialState();
    let worstBuffer = Infinity;
    let top = 0;
    for (let i = 0; i < 120; i++) {
      s = stepPlayer(s, bandwidthAt("congested", s.tick));
      worstBuffer = Math.min(worstBuffer, s.buffer);
      if (i > 10) top = Math.max(top, s.rung);
    }
    return { pass: s.stalls === 0 && top <= 1, detail: `120 s congested: highest quality ${LADDER[top]?.label}, lowest buffer ${worstBuffer.toFixed(1)} s, ${s.stalls} stalls` };
  },
  "C-PLAY-3": () => {
    const off = run("offline", 10);
    const back = run("good", 3, off);
    return { pass: off.stalled && off.stalls === 1 && !back.stalled, detail: `offline 10 s: buffering=${off.stalled}; 3 s after reconnecting: buffering=${back.stalled}` };
  },
  "C-PLAY-4": () => {
    const s = run("congested", 30, { ...initialState(), auto: false, manual: 3 });
    const kept = s.rung === 3;
    return { pass: kept, detail: `manual 1080p on a congested connection stays at ${LADDER[s.rung]?.label} (${s.stalls} stalls, which the viewer chose)` };
  },
};

export const BROWSER_CHECK_IDS = Object.keys(checks);

export function runBrowserCheck(id: string): CheckResult {
  const check = checks[id];
  if (!check) return { id, pass: false, detail: "no check with that id" };
  return { id, ...check() };
}
