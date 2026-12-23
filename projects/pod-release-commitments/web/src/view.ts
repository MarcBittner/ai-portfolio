export const percent = (chance: number) => `${Math.round(chance * 100)}%`;

export function standing(chance: number): "On track" | "At risk" | "Will miss" {
  if (chance >= 0.85) return "On track";
  return chance >= 0.5 ? "At risk" : "Will miss";
}
