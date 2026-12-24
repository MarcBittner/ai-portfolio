/** Windows tools often write UTF-16; everything else is read as UTF-8. */
export function decode(bytes: Uint8Array): string {
  const kind = bytes[0] === 0xff && bytes[1] === 0xfe ? "utf-16le" : bytes[0] === 0xfe && bytes[1] === 0xff ? "utf-16be" : "utf-8";
  return new TextDecoder(kind).decode(bytes);
}
