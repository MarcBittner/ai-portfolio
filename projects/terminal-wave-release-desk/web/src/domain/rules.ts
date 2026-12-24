export type FixKind = "firmware" | "key" | "inspect";
export const FIX_KINDS: FixKind[] = ["firmware", "key", "inspect"];

export interface Rules {
  fixes: Record<FixKind, { weeks: number; fee: number }>;
  stagingPerWeek: number;
  cover: number;
  confirmShare: number;
  confirmPace: number;
  silentDays: number;
  overdueDays: number;
}

export const DEFAULT_RULES: Rules = {
  fixes: { firmware: { weeks: 1, fee: 4 }, key: { weeks: 2, fee: 14 }, inspect: { weeks: 1, fee: 9 } },
  stagingPerWeek: 170,
  cover: 0.95,
  confirmShare: 0.95,
  confirmPace: 8,
  silentDays: 14,
  overdueDays: 30,
};

export const FIX_NAMES: Record<FixKind, string> = {
  firmware: "firmware update",
  key: "key injection",
  inspect: "inspection and booking in",
};
