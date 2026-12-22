// In-memory stand-in for a DynamoDB table: partition key, sort key, conditional write on version.
export type PriceRecord = { pk: string; sk: string; priceMills: number; version: number };

export class PriceTable {
  private rows = new Map<string, PriceRecord>();

  put(r: PriceRecord): "written" | "stale" {
    const key = `${r.pk}|${r.sk}`;
    const old = this.rows.get(key);
    if (old && old.version >= r.version) return "stale";
    this.rows.set(key, r);
    return "written";
  }

  query(pk: string): PriceRecord[] {
    return [...this.rows.values()].filter((r) => r.pk === pk).sort((a, b) => a.sk.localeCompare(b.sk));
  }
}
