export function seatLabel(row: number, seat: number): string {
  const letter = String.fromCharCode(65 + row);
  return `${letter}${seat}`;
}
