import { createHmac, timingSafeEqual } from "node:crypto";

export const DEMO_AUTH_TOKEN = "synthetic-demo-token-not-a-secret";

export function sign(token: string, url: string, params: Record<string, string>): string {
  const data = url + Object.keys(params).sort().map((k) => k + params[k]).join("");
  return createHmac("sha1", token).update(data).digest("base64");
}

export function validate(token: string, url: string, params: Record<string, string>, signature: string | undefined): boolean {
  if (!signature) return false;
  const a = Buffer.from(sign(token, url, params));
  const b = Buffer.from(signature);
  return a.length === b.length && timingSafeEqual(a, b);
}

export function esc(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

export function smsTwiml(text: string): string {
  return `<?xml version="1.0" encoding="UTF-8"?>\n<Response><Message>${esc(text)}</Message></Response>`;
}

export function voiceTwiml(say: string, action: string, hangup = false): string {
  if (hangup) return `<?xml version="1.0" encoding="UTF-8"?>\n<Response><Say voice="Polly.Joanna">${esc(say)}</Say><Hangup/></Response>`;
  return `<?xml version="1.0" encoding="UTF-8"?>\n<Response><Gather input="speech" action="${esc(action)}" speechTimeout="auto"><Say voice="Polly.Joanna">${esc(say)}</Say></Gather><Say>I did not hear anything. Goodbye.</Say></Response>`;
}

export function parseForm(body: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of new URLSearchParams(body)) out[k] = v;
  return out;
}

export function toForm(params: Record<string, string>): string {
  return new URLSearchParams(params).toString();
}
