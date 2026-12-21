export interface Item {
  id: string;
  from: "engineer" | "designer";
  theme: string;
  text: string;
  teams: number;
  severity: 1 | 2 | 3;
  effortDays: number;
}

export const ITEMS: Item[] = [
  { id: "f1", from: "engineer", theme: "docs", text: "Agent keeps picking PrimaryButton; nothing tells it the name is deprecated.", teams: 9, severity: 2, effortDays: 1 },
  { id: "f2", from: "designer", theme: "figma", text: "Figma variant names differ from React prop values (Large vs large).", teams: 6, severity: 3, effortDays: 2 },
  { id: "f3", from: "engineer", theme: "tokens", text: "Hex colours pasted from Figma bypass tokens in three apps.", teams: 4, severity: 2, effortDays: 2 },
  { id: "f4", from: "designer", theme: "components", text: "No Stepper component; teams build their own.", teams: 5, severity: 3, effortDays: 8 },
  { id: "f5", from: "engineer", theme: "docs", text: "Prop tables are images in the docs site; cannot be read by tools.", teams: 7, severity: 2, effortDays: 3 },
  { id: "f6", from: "designer", theme: "figma", text: "Tooltip has no usage example, so prototypes guess.", teams: 2, severity: 1, effortDays: 1 },
  { id: "f7", from: "engineer", theme: "components", text: "Modal focus trap loses focus inside nested portals.", teams: 3, severity: 3, effortDays: 4 },
];

export function rank(items: Item[], budgetDays: number) {
  const scored = items
    .map((i) => ({ ...i, impact: i.teams * i.severity, score: Math.round(((i.teams * i.severity) / i.effortDays) * 10) / 10 }))
    .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));
  let left = budgetDays;
  const plan = scored.map((i) => {
    const ship = i.effortDays <= left;
    if (ship) left -= i.effortDays;
    return { ...i, ship };
  });
  const themes: Record<string, number> = {};
  for (const i of plan) themes[i.theme] = (themes[i.theme] ?? 0) + i.impact;
  return { plan, daysUsed: budgetDays - left, themes };
}
