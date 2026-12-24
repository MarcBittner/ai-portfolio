import type { Data } from "./advice";
import { type Problem, type Read, type WarehouseFile, readActivity, readInbound, readRegister, readStandards, readWarehouse, readWaves } from "./files";
import type { FileKind } from "./sample";

const READERS = {
  warehouse: readWarehouse, register: readRegister, activity: readActivity, waves: readWaves, standards: readStandards, inbound: readInbound,
};
type Reads = { [K in FileKind]: ReturnType<(typeof READERS)[K]> };
export const FILE_KINDS = Object.keys(READERS) as FileKind[];

const empty = (kind: FileKind, data: unknown): boolean =>
  kind === "warehouse" ? !(data as WarehouseFile).rows.length && !(data as WarehouseFile).unreadable.length : !Object.keys(data as object).length;

export function check(kind: FileKind, text: string): Read<unknown> {
  const read = READERS[kind](text);
  return !read.error && empty(kind, read.data) ? { ...read, error: "No row could be read." } : read;
}

const last: Partial<Record<FileKind, { text: string; read: Read<unknown> }>> = {};
function cached(kind: FileKind, text: string): Read<unknown> {
  const hit = last[kind];
  if (hit?.text === text) return hit.read;
  const read = check(kind, text);
  last[kind] = { text, read };
  return read;
}

export function loadAll(files: Record<FileKind, string>, today: number): { data: Data; problems: Record<FileKind, Problem[]> } {
  const r = Object.fromEntries(FILE_KINDS.map((k) => [k, cached(k, files[k])])) as Reads;
  return {
    data: {
      today, warehouse: r.warehouse.data, register: r.register.data, activity: r.activity.data,
      waves: r.waves.data, standards: r.standards.data, inbound: r.inbound.data,
    },
    problems: Object.fromEntries(FILE_KINDS.map((k) => [k, r[k].problems])) as Record<FileKind, Problem[]>,
  };
}
