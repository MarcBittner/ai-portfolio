// The data lake: real Parquet bytes under S3-style keys, held in memory.
import { parquetReadObjects } from "hyparquet";
import { parquetWriteBuffer } from "hyparquet-writer";

export type LakeRow = { store: string; sku: string; price_mills: number };

export class Lake {
  private objects = new Map<string, ArrayBuffer>();

  write(tenant: string, day: string, rows: LakeRow[]) {
    const key = `prices/tenant=${tenant}/dt=${day}/price-book.parquet`;
    const body = parquetWriteBuffer({
      columnData: [
        { name: "store", type: "STRING", data: rows.map((r) => r.store) },
        { name: "sku", type: "STRING", data: rows.map((r) => r.sku) },
        { name: "price_mills", type: "INT32", data: rows.map((r) => r.price_mills) },
      ],
    });
    this.objects.set(key, body);
    return { key, bytes: body.byteLength };
  }

  async read(key: string): Promise<LakeRow[]> {
    const file = this.objects.get(key);
    if (!file) throw new Error(`no object ${key}`);
    return (await parquetReadObjects({ file })) as LakeRow[];
  }
}
