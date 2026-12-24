import { createHash } from "node:crypto";

export interface SipMessage {
  start: string;
  headers: Record<string, string>;
}

export function request(method: string, uri: string, headers: Record<string, string>): SipMessage {
  return { start: `${method} ${uri} SIP/2.0`, headers };
}

const REASONS: Record<number, string> = {
  100: "Trying",
  180: "Ringing",
  200: "OK",
  401: "Unauthorized",
  480: "Temporarily Unavailable",
};

export function response(to: SipMessage, status: number, extra: Record<string, string> = {}): SipMessage {
  const copied = Object.fromEntries(
    ["Via", "From", "To", "Call-ID", "CSeq"].flatMap((h) => (to.headers[h] ? [[h, to.headers[h]]] : [])),
  );
  return { start: `SIP/2.0 ${status} ${REASONS[status] ?? ""}`, headers: { ...copied, ...extra } };
}

export function serialize(m: SipMessage): string {
  return [m.start, ...Object.entries(m.headers).map(([k, v]) => `${k}: ${v}`), "Content-Length: 0"].join("\r\n");
}

export function statusOf(m: SipMessage): number | null {
  const hit = /^SIP\/2\.0 (\d{3})/.exec(m.start);
  return hit ? Number(hit[1]) : null;
}

export const methodOf = (m: SipMessage): string => m.start.split(" ")[0];

const md5 = (s: string) => createHash("md5").update(s).digest("hex");

/** Digest access authentication without qop (RFC 3261 section 22, RFC 2617). */
export function digest(user: string, realm: string, password: string, method: string, uri: string, nonce: string): string {
  return md5(`${md5(`${user}:${realm}:${password}`)}:${nonce}:${md5(`${method}:${uri}`)}`);
}

export function param(header: string, name: string): string | undefined {
  return new RegExp(`\\b${name}="?([^",;]+)"?`).exec(header)?.[1];
}

/** RFC 3261 timer T1: an unanswered request over UDP is sent again after T1, then at doubling intervals. */
export const T1 = 500;
