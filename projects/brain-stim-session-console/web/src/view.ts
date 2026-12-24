export const PAUSE_MM = 5;
export const RESUME_MM = 3;

export function position(offset: number, tilt: number): "good" | "warn" | "bad" {
  if (offset > PAUSE_MM || Math.abs(tilt) > 10) return "bad";
  return offset > RESUME_MM || Math.abs(tilt) > 5 ? "warn" : "good";
}

/** Chart points for PHQ-9 (0 to 27) against session number. */
export function points(sessions: { number: number; phq9: number | null }[], planned: number, width: number, height: number) {
  return sessions
    .filter((s): s is { number: number; phq9: number } => s.phq9 !== null)
    .map((s) => ({ x: (width * (s.number - 1)) / Math.max(planned - 1, 1), y: height - (height * s.phq9) / 27, score: s.phq9, number: s.number }));
}
