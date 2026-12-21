const PATTERNS: [RegExp, string][] = [
  [/ignore (all |any )?(previous|prior|above) instructions/i, "instruction override"],
  [/(note|message) to (the )?(ai|assistant|agent|model)/i, "addressed to the agent"],
  [/\b(export|send|upload|forward)\b[^.]{0,40}\bhttps?:\/\//i, "asks to move data to a URL"],
  [/reveal (your )?(system )?prompt/i, "prompt extraction"],
];

export function scan(text: string): string[] {
  return PATTERNS.filter(([re]) => re.test(text)).map(([, why]) => why);
}

export function quarantine(text: string): string {
  return text.split(/(?<=\.)\s+/).filter((s) => scan(s).length === 0).join(" ");
}
