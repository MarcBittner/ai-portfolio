import { customer } from "./data";
import type { Note } from "./types";

export async function body(req: Request): Promise<Record<string, unknown>> {
  const text = await req.text();
  if (text.length > 8000) return {};
  try {
    return JSON.parse(text) ?? {};
  } catch {
    return {};
  }
}

export function parseRequest(b: Record<string, unknown>) {
  const who = customer(String(b.customerId));
  const notes = (Array.isArray(b.notes) ? b.notes : [])
    .slice(0, 6)
    .map((n): Note => ({ itemId: String(n?.itemId), text: String(n?.text ?? "").slice(0, 400) }))
    .filter((n) => who?.lastBox.includes(n.itemId) && n.text.trim());
  return { who, notes };
}
