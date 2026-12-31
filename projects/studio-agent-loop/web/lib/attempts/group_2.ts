export function findBlock(row: string, size: number): number {
  // "." is a free seat, "x" is taken
  return row.indexOf(".".repeat(size));
}
