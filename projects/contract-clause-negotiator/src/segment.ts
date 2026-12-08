const HEADING = /(?<=[.;:"”)]\s)(?=(?:\d{1,2}(?:\.\d{1,2}){0,2}\.?\s+[A-Z"“])|(?:(?:ARTICLE|SECTION|Section|Article)\s+[\dIVX]+))/g;
const MAX = 900;

export function segment(text: string): string[] {
  const out: string[] = [];
  const blocks = text.replace(/\r/g, "").split(/\n\s*\n/).flatMap((b) => b.replace(/\s+/g, " ").split(HEADING));
  for (const raw of blocks) {
    let block = raw.trim();
    while (block.length > MAX) {
      let cut = block.lastIndexOf(". ", MAX);
      if (cut < MAX / 3) cut = block.lastIndexOf(" ", MAX);
      if (cut <= 0) cut = MAX;
      out.push(block.slice(0, cut + 1).trim());
      block = block.slice(cut + 1).trim();
    }
    if (block.length >= 25) out.push(block);
  }
  return out;
}
