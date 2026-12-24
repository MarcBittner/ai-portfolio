import type { Arch, MacFacts } from "./types.ts";

const view = (b: Uint8Array) => new DataView(b.buffer, b.byteOffset, b.byteLength);
const decode = (b: Uint8Array) => new TextDecoder().decode(b);
const CPU: Record<number, Arch> = { 0x01000007: "x64", 0x0100000c: "arm64" };

export async function inflate(bytes: Uint8Array, format: "deflate-raw" | "gzip"): Promise<Uint8Array> {
  const stream = new Blob([bytes as BlobPart]).stream().pipeThrough(new DecompressionStream(format));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

/** Lists the archive from its central directory, so a 100 MB zip is not unpacked to read four small files. */
function zipEntries(bytes: Uint8Array): Map<string, () => Promise<Uint8Array>> {
  const v = view(bytes);
  let end = bytes.length - 22;
  while (end >= 0 && end > bytes.length - 65558 && v.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0 || v.getUint32(end, true) !== 0x06054b50) throw new Error("not a zip archive, or cut off");
  const entries = new Map<string, () => Promise<Uint8Array>>();
  let at = v.getUint32(end + 16, true);
  for (let i = v.getUint16(end + 10, true); i > 0; i--) {
    if (v.getUint32(at, true) !== 0x02014b50) throw new Error("the zip directory is damaged");
    const method = v.getUint16(at + 10, true);
    const size = v.getUint32(at + 20, true);
    const nameLength = v.getUint16(at + 28, true);
    const local = v.getUint32(at + 42, true);
    entries.set(decode(bytes.subarray(at + 46, at + 46 + nameLength)), async () => {
      const start = local + 30 + v.getUint16(local + 26, true) + v.getUint16(local + 28, true);
      const data = bytes.subarray(start, start + size);
      return method === 0 ? data : inflate(data, "deflate-raw");
    });
    at += 46 + nameLength + v.getUint16(at + 30, true) + v.getUint16(at + 32, true);
  }
  return entries;
}

function cString(bytes: Uint8Array, at: number): string {
  let end = at;
  while (bytes[end]) end++;
  return decode(bytes.subarray(at, end));
}

function readSlice(bytes: Uint8Array): { teamId: string | null; hardened: boolean } {
  const v = view(bytes);
  const unsigned = { teamId: null, hardened: false };
  let at = 32;
  for (let i = v.getUint32(16, true); i > 0; i--) {
    if (v.getUint32(at, true) === 0x1d) {
      const base = v.getUint32(at + 8, true);
      if (v.getUint32(base) !== 0xfade0cc0) return unsigned;
      for (let n = 0; n < v.getUint32(base + 8); n++) {
        const blob = base + v.getUint32(base + 16 + n * 8);
        if (v.getUint32(blob) !== 0xfade0c02) continue;
        const team = v.getUint32(blob + 8) >= 0x20200 ? v.getUint32(blob + 48) : 0;
        return { teamId: team ? cString(bytes, blob + team) : null, hardened: (v.getUint32(blob + 12) & 0x10000) !== 0 };
      }
    }
    at += v.getUint32(at + 4, true);
  }
  return unsigned;
}

export function readProgram(bytes: Uint8Array): Pick<MacFacts, "archs" | "teamId" | "hardened"> {
  const v = view(bytes);
  if (v.getUint32(0) === 0xcafebabe) {
    const slices = Array.from({ length: v.getUint32(4) }, (_, i) => ({
      cpu: v.getUint32(8 + i * 20), at: v.getUint32(16 + i * 20), size: v.getUint32(20 + i * 20),
    }));
    return {
      archs: slices.map((s) => CPU[s.cpu]).filter((a) => a !== undefined),
      ...readSlice(bytes.subarray(slices[0]!.at, slices[0]!.at + slices[0]!.size)),
    };
  }
  if (v.getUint32(0, true) !== 0xfeedfacf) throw new Error("the program inside the app is not a 64-bit Mac program");
  const arch = CPU[v.getUint32(4, true)];
  return { archs: arch ? [arch] : [], ...readSlice(bytes) };
}

export async function readMacZip(bytes: Uint8Array): Promise<MacFacts> {
  const facts: MacFacts = {
    problem: null, bundleId: null, version: null, minimumOs: null, archs: [], teamId: null, hardened: false, stapled: false,
  };
  try {
    const entries = zipEntries(bytes);
    const plistName = [...entries.keys()].find((n) => /^[^/]+\.app\/Contents\/Info\.plist$/.test(n));
    if (!plistName) throw new Error("no .app at the top of the zip");
    const root = plistName.slice(0, -"Info.plist".length);
    const plist = decode(await entries.get(plistName)!());
    if (plist.startsWith("bplist")) throw new Error("Info.plist is in binary form; this desk reads the XML form");
    const value = (key: string) => new RegExp(`<key>${key}</key>\\s*<string>([^<]*)</string>`).exec(plist)?.[1] ?? null;
    facts.bundleId = value("CFBundleIdentifier");
    facts.version = value("CFBundleShortVersionString");
    facts.minimumOs = value("LSMinimumSystemVersion");
    const ticket = await entries.get(`${root}CodeResources`)?.();
    facts.stapled = ticket !== undefined && decode(ticket.subarray(0, 4)) === "s8ch";
    const program = entries.get(`${root}MacOS/${value("CFBundleExecutable")}`);
    if (!program) throw new Error("the program named in Info.plist is not in the zip");
    Object.assign(facts, readProgram(await program()));
  } catch (error) {
    facts.problem = error instanceof RangeError ? "the archive is damaged" : (error as Error).message;
  }
  return facts;
}
