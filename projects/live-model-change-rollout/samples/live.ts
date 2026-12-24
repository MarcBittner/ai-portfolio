// One row per use of the product. Billing reads it.
export interface UsageEvent {
  id: UInt64;
  at: DateTime;
  accountId: string;
  event: LowCardinality<string>;
  region: LowCardinality<string>;
  units: string;
}

export const UsageEvents = new OlapTable<UsageEvent>("UsageEvents", {
  orderByFields: ["at", "id"],
  partitionBy: "toYYYYMM(at)",
});
