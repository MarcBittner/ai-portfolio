export const normalize = (raw: string) => raw.trim().toUpperCase()

// A handheld scanner or a paste can deliver several barcodes at once.
export function addScans(list: string[], raw: string): string[] {
  const added = raw.split(/[\s,;]+/).map(normalize).filter(Boolean)
  return [...new Set([...list, ...added])]
}

export const cardCount = (n: number) => `${n} ${n === 1 ? 'card' : 'cards'}`
