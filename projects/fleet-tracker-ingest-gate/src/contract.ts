export type FieldType = "string" | "number" | "timestamp";
export type Rule = { type: FieldType; required: boolean };
export type Contract = Record<string, Rule>;
export type Message = Record<string, unknown>;

export const CONTRACT_V1: Contract = {
  event_id: { type: "string", required: true },
  device_id: { type: "string", required: true },
  equipment_id: { type: "string", required: true },
  firmware: { type: "string", required: true },
  recorded_at: { type: "timestamp", required: true },
  lat: { type: "number", required: true },
  lon: { type: "number", required: true },
  engine_hours: { type: "number", required: true },
  battery_pct: { type: "number", required: false },
};

function matches(type: FieldType, value: unknown): boolean {
  if (type === "number") return typeof value === "number" && Number.isFinite(value);
  if (typeof value !== "string" || value === "") return false;
  return type === "string" || !Number.isNaN(Date.parse(value));
}

/** Unknown fields are accepted so newer firmware can ship before the consumers do. */
export function validate(contract: Contract, message: unknown): string[] {
  if (typeof message !== "object" || message === null || Array.isArray(message)) return ["payload is not a JSON object"];
  const m = message as Message;
  const errors: string[] = [];
  for (const [name, rule] of Object.entries(contract)) {
    if (m[name] === undefined || m[name] === null) {
      if (rule.required) errors.push(`${name} is missing`);
    } else if (!matches(rule.type, m[name])) {
      errors.push(`${name} is not a ${rule.type}`);
    }
  }
  return errors;
}
