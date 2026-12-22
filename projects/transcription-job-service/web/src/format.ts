export const seconds = (s: number) => (s ? `${s.toFixed(1)} s` : "-");
export const money = (d: number) => `$${d.toFixed(3)}`;
export const perMediaHour = (cost: number, mediaMinutes: number) =>
  mediaMinutes ? money((cost / mediaMinutes) * 60) : "-";
export const stateLabel: Record<string, string> = { queued: "Waiting", running: "Transcribing", done: "Done", dead: "Needs a person" };
