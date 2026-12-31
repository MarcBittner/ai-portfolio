export function findBlock(row: string, size: number): number {
  // "." is a free seat, "x" is taken
  const at = row.indexOf(".".repeat(size - 1));
  return at;
}
