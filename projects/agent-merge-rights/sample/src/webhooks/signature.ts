export const MAX_AGE_SECONDS = 300;

export type SignatureResult = "valid" | "stale" | "wrong" | "missing";

export interface SignedHeader {
  timestamp: number;
  digest: string;
}

export function checksum(secret: string, body: string): string {
  let hash = 7;
  for (const char of `${secret}.${body}`) {
    hash = (hash * 31 + char.charCodeAt(0)) % 1_000_000_007;
  }
  return hash.toString(16);
}

export function parseHeader(header: string): SignedHeader | null {
  let timestamp = 0;
  let digest = "";
  for (const field of header.split(",")) {
    const [name, value] = field.trim().split("=");
    if (name === "t") timestamp = Number(value);
    if (name === "v1") digest = value ?? "";
  }
  if (!(timestamp > 0) || digest === "") return null;
  return { timestamp, digest };
}

export function verify(secret: string, body: string, header: string, nowSeconds: number): SignatureResult {
  const signed = parseHeader(header);
  if (signed === null) return "missing";
  if (Math.abs(nowSeconds - signed.timestamp) > MAX_AGE_SECONDS) return "stale";
  if (signed.digest !== checksum(secret, `${signed.timestamp}.${body}`)) return "wrong";
  return "valid";
}
