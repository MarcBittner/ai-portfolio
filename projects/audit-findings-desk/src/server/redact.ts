const PATTERNS: [string, RegExp][] = [
  // Transaction hashes have the same shape; removing one costs less than leaking a key.
  ["32-byte hex value (possible private key)", /\b(0x)?[0-9a-fA-F]{64}\b/g],
  ["RPC URL with API key", /https?:\/\/[^\s"']*(?:infura\.io|alchemy\.com|alchemyapi\.io|quiknode\.pro)\/[^\s"']+/gi],
  ["recovery phrase", /\b(?:mnemonic|seed(?: phrase)?)\s*[:=]\s*["']?(?:[a-z]+[ \t]+){11,23}[a-z]+["']?/gi],
  ["API key", /\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{8,}\b|\bAKIA[0-9A-Z]{16}\b/g],
];

export function redact(text: string): { text: string; removed: string[] } {
  const removed: string[] = [];
  for (const [label, re] of PATTERNS)
    text = text.replace(re, () => {
      removed.push(label);
      return `[removed: ${label}]`;
    });
  return { text, removed };
}
