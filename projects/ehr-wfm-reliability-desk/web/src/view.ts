export const percent = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;
export const burn = (x: number) => `${x.toFixed(1)}x`;
export const budget = (left: number) => (left < 0 ? `Overspent by ${percent(-left)}` : `${percent(left)} left`);
export const hoursPerMonth = (tasks: { owner: string; per_month: number; minutes: number }[]) =>
  Math.round(tasks.filter((t) => t.owner !== "SRE").reduce((sum, t) => sum + t.per_month * t.minutes, 0) / 60);
