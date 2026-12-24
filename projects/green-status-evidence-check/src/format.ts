export const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

export function longDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return `${MONTHS[m - 1]} ${d}, ${y}`;
}

export const shortDate = (iso: string) => longDate(iso).replace(/^(\w{3})\w*/, "$1").replace(/, \d+$/, "");
