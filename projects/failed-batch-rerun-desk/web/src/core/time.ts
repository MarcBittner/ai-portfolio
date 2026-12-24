export const clock = (s: number) => {
  const m = Math.floor(s / 60);
  return `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
};
/** The minute in which something is over, rounded up, so that a run which ends after the cut-off never shows the same time. */
export const endClock = (s: number) => clock(Math.ceil(s / 60) * 60);
export const seconds = (text: string): number | null => {
  const m = /^(\d{1,2}):(\d\d)(?::(\d\d))?$/.exec(text.trim());
  return m && +m[1] <= 24 && +m[2] < 60 && +(m[3] ?? 0) < 60 && (+m[1] < 24 || (+m[2] === 0 && +(m[3] ?? 0) === 0))
    ? +m[1] * 3600 + +m[2] * 60 + +(m[3] ?? 0) : null;
};
