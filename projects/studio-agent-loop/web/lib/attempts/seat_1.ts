export function seatLabel(row: number, seat: number): string {
  const letter = String.fromCharCode(64 + row);
  return `${letter}${seat}`;
}
