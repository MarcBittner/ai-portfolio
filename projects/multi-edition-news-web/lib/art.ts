export function hashHue(seed: string): number {
  let h = 0;
  for (const c of seed) h = (h * 31 + c.charCodeAt(0)) % 360;
  return h;
}

export function artSvg(seed: string): string {
  const hue = hashHue(seed);
  const bars = Array.from({ length: 8 }, (_, i) => {
    const height = 90 + ((hue * (i + 3)) % 220);
    return `<rect x="${60 + i * 140}" y="${520 - height}" width="90" height="${height}" fill="hsl(${(hue + i * 12) % 360} 55% 62%)"/>`;
  }).join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 600" width="1200" height="600"><rect width="1200" height="600" fill="hsl(${hue} 40% 18%)"/>${bars}<rect y="520" width="1200" height="4" fill="#fff" opacity=".6"/></svg>`;
}
