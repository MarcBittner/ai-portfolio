import type { Finishes, Way } from "./types";

const identityFinish = (ways: Way[], f: Finishes) => {
  const id = ways.find((w) => w.kind === "identity");
  return id ? (f[id.id] ?? Infinity) : Infinity;
};

/** When the account inside an app is gone, which is not the same as nobody being able to open it. */
export function deactivatedAt(w: Way, ways: Way[], f: Finishes, forced: string[] = []): number {
  const own = f[w.id] ?? Infinity;
  if (forced.includes(w.id) || w.removal !== "removes") return own;
  return Math.min(own, identityFinish(ways, f) + w.removalMinutes);
}

/** Worst case: the last session was opened just before sign-in was blocked. */
export function closesAt(w: Way, ways: Way[], f: Finishes, forced: string[] = []): number {
  const own = f[w.id] ?? Infinity;
  if (w.kind === "device") return Math.max(own, w.onlineIn ?? Infinity);
  if (w.kind === "identity" || forced.includes(w.id)) return own;
  if (w.kind === "app") {
    const session = w.signIn === "sso" ? identityFinish(ways, f) + (w.sessionMinutes ?? Infinity) : Infinity;
    return Math.min(deactivatedAt(w, ways, f), session);
  }
  const parent = ways.find((p) => p.id === w.closesWith);
  return parent ? Math.min(own, deactivatedAt(parent, ways, f, forced)) : own;
}

/** The ticked steps, done one after the other by one person in list order. */
export function checklistFinishes(ways: Way[]): Finishes {
  let t = 0;
  const f: Finishes = {};
  for (const w of ways) if (w.onChecklist && w.handsOn !== null) f[w.id] = t += w.handsOn;
  return f;
}
