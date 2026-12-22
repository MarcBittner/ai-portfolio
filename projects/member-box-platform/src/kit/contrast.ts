function channel(v: number): number {
  const c = v / 255;
  return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string): number {
  const n = parseInt(hex.slice(1), 16);
  return 0.2126 * channel((n >> 16) & 255) + 0.7152 * channel((n >> 8) & 255) + 0.0722 * channel(n & 255);
}

export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// WCAG 2.1 success criterion 1.4.3, normal-size text.
export const MIN_TEXT_CONTRAST = 4.5;

export function releaseCheck(accent: string): { ok: boolean; ratio: number } {
  const ratio = contrastRatio(accent, "#ffffff");
  return { ok: ratio >= MIN_TEXT_CONTRAST, ratio: Math.round(ratio * 100) / 100 };
}
