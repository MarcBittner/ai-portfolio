import { CONTRACT_V1, validate, type Contract, type Message } from "./contract.js";

/** Fields the ingest writer and the database columns depend on. */
const STORED: Record<string, string> = {
  event_id: "the idempotency key; resent events would be counted twice",
  device_id: "which tracker sent the event",
  equipment_id: "which machine the event belongs to",
  recorded_at: "ordering; a late event could overwrite a newer position",
  lat: "the map position",
  lon: "the map position",
  engine_hours: "service scheduling and billing",
};

export type Review = {
  verdict: "approved" | "blocked";
  replayed: number;
  rejected: number;
  trackersAffected: number;
  trackersTotal: number;
  byFirmware: { firmware: string; trackers: number; rejected: number; reason: string }[];
  standards: { rule: string; passed: boolean; detail: string }[];
  advice: string[];
};

export function review(proposed: Contract, recorded: Message[]): Review {
  const broken = new Map<string, { trackers: Set<string>; rejected: number; reasons: Set<string> }>();
  const trackers = new Set<string>();
  const affected = new Set<string>();
  let rejected = 0;
  for (const message of recorded) {
    const device = String(message.device_id);
    trackers.add(device);
    const errors = validate(proposed, message);
    if (!errors.length) continue;
    rejected++;
    affected.add(device);
    const firmware = String(message.firmware);
    const row = broken.get(firmware) ?? { trackers: new Set<string>(), rejected: 0, reasons: new Set<string>() };
    row.trackers.add(device);
    row.rejected++;
    errors.forEach((e) => row.reasons.add(e));
    broken.set(firmware, row);
  }

  const unreadable = Object.keys(STORED).filter(
    (f) => !proposed[f] || !proposed[f].required || proposed[f].type !== CONTRACT_V1[f].type,
  );
  const newRequired = Object.keys(proposed).filter((f) => proposed[f].required && !CONTRACT_V1[f]?.required);
  const standards = [
    {
      rule: "Every message already in the field still passes",
      passed: rejected === 0,
      detail: rejected ? `${rejected} of ${recorded.length} recorded messages would go to the dead-letter queue` : `${recorded.length} recorded messages replayed, none rejected`,
    },
    {
      rule: "Consumers and database can still read what they store",
      passed: unreadable.length === 0,
      detail: unreadable.length ? unreadable.map((f) => `${f}: ${STORED[f]}`).join("; ") : "no stored field removed, retyped or made optional",
    },
    {
      rule: "A new field starts optional",
      passed: newRequired.length === 0,
      detail: newRequired.length ? `${newRequired.join(", ")} became required` : "no new required field",
    },
  ];
  const passed = standards.every((s) => s.passed);
  return {
    verdict: passed ? "approved" : "blocked",
    replayed: recorded.length,
    rejected,
    trackersAffected: affected.size,
    trackersTotal: trackers.size,
    byFirmware: [...broken.entries()]
      .map(([firmware, r]) => ({ firmware, trackers: r.trackers.size, rejected: r.rejected, reason: [...r.reasons].join(", ") }))
      .sort((a, b) => a.firmware.localeCompare(b.firmware)),
    standards,
    advice: passed
      ? ["Safe to roll out: deploy consumers first, then firmware."]
      : [
          "Add the new shape as an optional field next to the old one.",
          "Teach consumers to read both, deploy them, then update firmware.",
          "Retire the old field only after no tracker has sent it for a full billing cycle.",
        ],
  };
}

export function parseContract(input: unknown): Contract {
  if (typeof input !== "object" || input === null || Array.isArray(input)) throw new Error("The contract must be a JSON object of fields.");
  const entries = Object.entries(input);
  if (!entries.length || entries.length > 40) throw new Error("The contract needs between 1 and 40 fields.");
  for (const [name, rule] of entries) {
    const r = rule as Partial<{ type: string; required: unknown }> | null;
    if (!r || !["string", "number", "timestamp"].includes(String(r.type)) || typeof r.required !== "boolean")
      throw new Error(`${name} needs "type" (string, number or timestamp) and "required" (true or false).`);
  }
  return input as Contract;
}

const without = (name: string): Contract => Object.fromEntries(Object.entries(CONTRACT_V1).filter(([k]) => k !== name));

export const PROPOSALS: { id: string; label: string; contract: Contract }[] = [
  { id: "rename", label: "Rename engine_hours to run_hours", contract: { ...without("engine_hours"), run_hours: { type: "number", required: true } } },
  { id: "battery", label: "Make battery_pct required", contract: { ...CONTRACT_V1, battery_pct: { type: "number", required: true } } },
  { id: "fuel", label: "Add fuel_pct as an optional field", contract: { ...CONTRACT_V1, fuel_pct: { type: "number", required: false } } },
];
