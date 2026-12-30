export type ConditionId = "standard" | "heavy" | "stiff" | "light" | "busy";
export type Choice = { training: "nominal" | "randomized"; model: "full" | "compressed"; collected: ConditionId[]; bar: number };
export type Row = { id: ConditionId; name: string; note: string; ok: number; trials: number; too_fast: number; rate: number; low: number; passed: boolean; collected: boolean };
export type Result = {
  ship: boolean; reasons: string[]; rows: Row[]; weakest: ConditionId | null; sim_rate: number; floor_rate: number; note: string;
  compute: { name: string; latency_ms: number; watts: number; throttled: boolean; latency_ok: boolean };
  spend: { teleop_hours: number; gpu_hours: number; dollars: number };
};
export type Site = { conditions: Record<ConditionId, { name: string; mass: number; friction: number; extra_delay: number }>; latency_budget_ms: number; power_budget_w: number };
export type Trial = { placed: boolean; too_fast: boolean; seconds: number | null; peak_speed: number; speed_limit: number; target: number; path: number[] };

export const START: Choice = { training: "nominal", model: "full", collected: [], bar: 85 };

export const TOUR: { at: string; title: string; text: string; choice: Choice }[] = [
  { at: "verdict", title: "Perfect in simulation", text: "The skill was trained on one tidy simulated tote and places it every time there. On the floor trials it does not.", choice: START },
  { at: "setup", title: "Vary the simulation", text: "Now the simulator changes weight, joint drag and delay while it trains. Better, but still held.", choice: { ...START, training: "randomized" } },
  { at: "setup", title: "Fit the robot's computer", text: "The full model overheats the chip and answers late, so the arm overshoots. The 8-bit model is inside the budget.", choice: { ...START, training: "randomized", model: "compressed" } },
  { at: "floor", title: "Collect where it fails", text: "Teleoperators record the weakest condition and the skill is trained again. The bill is shown.", choice: { ...START, training: "randomized", model: "compressed", collected: ["heavy"] } },
  { at: "verdict", title: "Ready to ship", text: "One more round on the next weakest condition and every condition clears the bar. The note says what was decided and why.", choice: { ...START, training: "randomized", model: "compressed", collected: ["heavy", "stiff"] } },
];

/** SVG points for the arm's position over time; y grows downward. */
export function points(path: number[], target: number, width = 300, height = 120): string {
  const top = Math.max(target * 1.4, ...path);
  return path.map((x, i) => `${((i / Math.max(1, path.length - 1)) * width).toFixed(1)},${(height - (Math.max(0, x) / top) * height).toFixed(1)}`).join(" ");
}

export function targetY(path: number[], target: number, height = 120): number {
  return height - (target / Math.max(target * 1.4, ...path)) * height;
}
