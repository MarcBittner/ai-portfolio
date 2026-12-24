import type { Data } from "./advice";
import { type Problem, type Read, readActivity, readInbound, readRegister, readStandards, readWarehouse, readWaves } from "./files";
import type { FileKind } from "./sample";

const READERS = {
  warehouse: readWarehouse, register: readRegister, activity: readActivity, waves: readWaves, standards: readStandards, inbound: readInbound,
};
type Reads = { [K in FileKind]: ReturnType<(typeof READERS)[K]> };
export const FILE_KINDS = Object.keys(READERS) as FileKind[];

export const check = (kind: FileKind, text: string): Read<unknown> => READERS[kind](text);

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
