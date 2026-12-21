import { newWarehouse, type Run } from "./pipeline";
import type { GoldClientMonth, SilverDeal } from "./schemas";

export type ReadModel = {
  deals: SilverDeal[];
  gold: GoldClientMonth[];
  syncedAt: string | null;
  syncCount: number;
};

type State = { warehouse: ReturnType<typeof newWarehouse>; readModel: ReadModel; runs: Run[] };

const g = globalThis as unknown as { __medallion?: State };

export function freshState(): State {
  return { warehouse: newWarehouse(), readModel: { deals: [], gold: [], syncedAt: null, syncCount: 0 }, runs: [] };
}

export function state(): State {
  return (g.__medallion ??= freshState());
}

export function resetState() {
  g.__medallion = freshState();
}
