import type { Row } from "./types";

export const row = (key: string, code: string, more: Partial<Row> = {}): Row => ({
  instance: `I-${key}`, time: "02:10:00", record: "salesorder", key, parent: "", keySent: true, amount: 0, status: 400, code, message: "", ...more });
