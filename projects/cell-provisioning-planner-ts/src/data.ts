import { readFileSync } from "node:fs";
import { parse } from "yaml";
import { type Rec, dump } from "./model.js";

const DIR = "scenarios";
const POLICY = { max_wave_traffic: 30, max_major_step: 1 };
const read = (name: string): Rec => parse(readFileSync(`${DIR}/${name}.yaml`, "utf8"));

export interface Scenario {
  id: string;
  title: string;
  blurb: string;
  guided: boolean;
  expected: Set<string>;
  text: string;
}

const make = (id: string, expected: string[]): Scenario => {
  const s = read(id);
  const fleet = read("fleet");
  return {
    id, title: s.title, blurb: s.blurb, guided: s.guided, expected: new Set(expected),
    text: dump({ title: s.title, policy: POLICY, cells: fleet.cells, routing: fleet.routing, changes: s.changes, rollout: s.rollout }),
  };
};

export const SCENARIOS: Record<string, Scenario> = Object.fromEntries([
  make("release-2026-12", [
    "QUOTA_EXCEEDED:cell-usw2-a", "PARTITION_MISMATCH:cell-gov-w1", "UPGRADE_SKEW:cell-gov-e1", "UNMANAGED_DRIFT:cell-use1-a",
    "DR_PAIR_COLLISION:cell-euw1-a,cell-euw2-a",
  ]),
  make("router-all-at-once", [
    "BLAST_RADIUS:cell-euw1-a,cell-euw2-a,cell-gov-e1,cell-gov-w1,cell-use1-a,cell-use1-stg,cell-usw2-a",
    "DR_PAIR_COLLISION:cell-use1-a,cell-usw2-a", "DR_PAIR_COLLISION:cell-euw1-a,cell-euw2-a", "DR_PAIR_COLLISION:cell-gov-e1,cell-gov-w1",
  ]),
  make("capacity-nudge", []),
].map((s) => [s.id, s]));
