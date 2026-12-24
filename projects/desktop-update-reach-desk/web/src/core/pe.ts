import { child, children, type Der, equal, oid, readDer, text, time } from "./der.ts";
import type { WinFacts, WinSignature } from "./types.ts";

const DN: Record<string, string> = {
  "2.5.4.3": "CN", "2.5.4.5": "SERIALNUMBER", "2.5.4.6": "C", "2.5.4.7": "L", "2.5.4.8": "S", "2.5.4.9": "STREET",
  "2.5.4.10": "O", "2.5.4.11": "OU", "1.2.840.113549.1.9.1": "E",
};
const DIGESTS: Record<string, string> = {
  "1.3.14.3.2.26": "SHA-1", "2.16.840.1.101.3.4.2.1": "SHA-256", "2.16.840.1.101.3.4.2.2": "SHA-384", "2.16.840.1.101.3.4.2.3": "SHA-512",
};
const RFC3161 = "1.3.6.1.4.1.311.3.3.1";
const COUNTERSIGNATURE = "1.2.840.113549.1.9.6";
const SIGNING_TIME = "1.2.840.113549.1.9.5";

interface Layout {
  checksumAt: number;
  directoryAt: number;
  certAt: number;
  certSize: number;
  sections: { name: string; at: number; size: number }[];
}

const view = (b: Uint8Array) => new DataView(b.buffer, b.byteOffset, b.byteLength);

function layout(bytes: Uint8Array): Layout {
  const v = view(bytes);
  if (bytes.length < 64 || v.getUint16(0, true) !== 0x5a4d) throw new Error("not a Windows program");
  const pe = v.getUint32(60, true);
  if (pe + 24 > bytes.length || v.getUint32(pe, true) !== 0x4550) throw new Error("not a Windows program");
  const optional = pe + 24;
  const directories = optional + (v.getUint16(optional, true) === 0x20b ? 112 : 96);
  const table = optional + v.getUint16(pe + 20, true);
  const sections = Array.from({ length: v.getUint16(pe + 6, true) }, (_, i) => {
    const at = table + i * 40;
    return {
      name: new TextDecoder().decode(bytes.subarray(at, at + 8)).replace(/\0+$/, ""),
      size: v.getUint32(at + 16, true), at: v.getUint32(at + 20, true),
    };
  });
  return {
    checksumAt: optional + 64, directoryAt: directories + 32,
    certAt: v.getUint32(directories + 32, true), certSize: v.getUint32(directories + 36, true), sections,
  };
}

function productVersion(bytes: Uint8Array, sections: Layout["sections"]): string | null {
  const section = sections.find((s) => s.name === ".rsrc");
  if (!section) return null;
  const words = new TextDecoder("utf-16le").decode(bytes.subarray(section.at, section.at + section.size));
  const at = words.indexOf("ProductVersion\0");
  return at < 0 ? null : (/^\0*([^\0]+)/.exec(words.slice(at + 14, at + 80))?.[1]?.trim() ?? null);
}

export async function hash(algorithm: string, bytes: Uint8Array): Promise<Uint8Array> {
  return new Uint8Array(await crypto.subtle.digest(algorithm, bytes as BufferSource));
}

export function base64(bytes: Uint8Array): string {
  return btoa(String.fromCharCode(...bytes));
}

/** The Authenticode digest leaves out the checksum, the certificate pointer and the certificate itself. */
function authenticodeInput(bytes: Uint8Array, l: Layout): Uint8Array {
  const parts = [
    bytes.subarray(0, l.checksumAt), bytes.subarray(l.checksumAt + 4, l.directoryAt),
    bytes.subarray(l.directoryAt + 8, l.certAt), bytes.subarray(l.certAt + l.certSize),
  ];
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const part of parts) {
    out.set(part, at);
    at += part.length;
  }
  return out;
}

function name(node: Der): { subject: Record<string, string>; subjectText: string } {
  const pairs = children(node).flatMap((set) =>
    children(set).map((pair) => {
      const id = oid(child(pair, 0));
      return [DN[id] ?? `OID.${id}`, text(child(pair, 1))] as const;
    }));
  // Windows prints the most specific part first, and quotes values that hold a separator.
  const quote = (value: string) => (/[,+=";<>#\n]|^\s|\s$/.test(value) ? `"${value.replaceAll('"', '""')}"` : value);
  return {
    subject: Object.fromEntries(pairs),
    subjectText: [...pairs].reverse().map(([k, v]) => `${k}=${quote(v)}`).join(", "),
  };
}

function signedData(der: Uint8Array) {
  const parts = children(child(child(readDer(der), 1), 0));
  const signer = parts.at(-1);
  const content = parts[2];
  const certificates = parts.find((p) => p.tag === 0xa0);
  if (!signer || !content || !certificates) throw new Error("signature data has an unexpected shape");
  return { content, certificates: children(certificates), signer: child(signer, 0) };
}

function attribute(set: Der | undefined, id: string): Der | null {
  const found = set && children(set).find((a) => oid(child(a, 0)) === id);
  return found ? child(child(found, 1), 0) : null;
}

function countersignedAt(signer: Der): Date | null {
  const extra = children(signer).find((c) => c.tag === 0xa1);
  const token = attribute(extra, RFC3161);
  if (token) {
    const info = readDer(child(child(signedData(token.raw).content, 1), 0).body);
    const generated = children(info).find((c) => c.tag === 0x18);
    return generated ? time(generated) : null;
  }
  const legacy = attribute(extra, COUNTERSIGNATURE);
  const signedAt = legacy && attribute(children(legacy).find((c) => c.tag === 0xa0), SIGNING_TIME);
  return signedAt ? time(signedAt) : null;
}

async function readSignature(bytes: Uint8Array, l: Layout): Promise<WinSignature> {
  const none = { subject: {}, subjectText: "", notBefore: null, notAfter: null, timestamp: null };
  if (!l.certAt || !l.certSize) return { state: "none", ...none };
  try {
    if (l.certAt + l.certSize > bytes.length) throw new Error("the signature is cut off");
    const length = view(bytes).getUint32(l.certAt, true);
    const { content, certificates, signer } = signedData(bytes.subarray(l.certAt + 8, l.certAt + length));
    const serial = child(child(signer, 1), 1).body;
    const certificate = certificates.find((c) => {
      const fields = children(child(c, 0));
      return equal(fields[fields[0]!.tag === 0xa0 ? 1 : 0]!.body, serial);
    });
    if (!certificate) throw new Error("the signer's certificate is missing");
    const fields = children(child(certificate, 0));
    const base = fields[0]!.tag === 0xa0 ? 1 : 0;
    const validity = fields[base + 3]!;
    const digest = child(child(child(content, 1), 0), 1);
    const algorithm = DIGESTS[oid(child(child(digest, 0), 0))];
    if (!algorithm) throw new Error("the signature uses an unknown digest");
    const intact = equal(await hash(algorithm, authenticodeInput(bytes, l)), child(digest, 1).body);
    return {
      state: intact ? "intact" : "altered", ...name(fields[base + 4]!),
      notBefore: time(child(validity, 0)), notAfter: time(child(validity, 1)), timestamp: countersignedAt(signer),
    };
  } catch {
    return { state: "unreadable", ...none };
  }
}

export async function readInstaller(bytes: Uint8Array): Promise<WinFacts> {
  try {
    const l = layout(bytes);
    return { version: productVersion(bytes, l.sections), signature: await readSignature(bytes, l) };
  } catch {
    return {
      version: null,
      signature: { state: "unreadable", subject: {}, subjectText: "", notBefore: null, notAfter: null, timestamp: null },
    };
  }
}

function peChecksum(bytes: Uint8Array, checksumAt: number): number {
  let sum = 0;
  for (let i = 0; i < bytes.length; i += 2) {
    if (i === checksumAt || i === checksumAt + 2) continue;
    sum += bytes[i]! | ((bytes[i + 1] ?? 0) << 8);
    sum = (sum & 0xffff) + (sum >>> 16);
  }
  return (((sum & 0xffff) + (sum >>> 16)) & 0xffff) + bytes.length;
}

/**
 * Undoes the signing and returns the SHA-512 of each file it can have started from. Signing pads the file to
 * 8 bytes and rewrites the checksum, so the padding length and the former checksum have to be tried. The size in
 * the feed, where there is one, settles the padding: two hashes of a 250 MB file instead of sixteen.
 */
export async function hashesBeforeSigning(bytes: Uint8Array, sizeInFeed: number | null = null): Promise<string[]> {
  let l: Layout;
  try {
    l = layout(bytes);
  } catch {
    return [];
  }
  if (!l.certAt || l.certAt + l.certSize < bytes.length || l.certAt > bytes.length) return [];
  const plain = bytes.slice(0, l.certAt);
  plain.fill(0, l.directoryAt, l.directoryAt + 8);
  const out: string[] = [];
  for (let pad = 0; pad < 8 && (pad === 0 || plain[plain.length - pad] === 0); pad++) {
    const candidate = plain.subarray(0, plain.length - pad);
    if (sizeInFeed !== null && candidate.length !== sizeInFeed) continue;
    for (const checksum of [0, peChecksum(candidate, l.checksumAt)]) {
      view(candidate).setUint32(l.checksumAt, checksum, true);
      out.push(base64(await hash("SHA-512", candidate)));
    }
  }
  return out;
}
