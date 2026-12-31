export function nextShipDate(orderDate: string): string {
  const d = new Date(orderDate + "T00:00:00Z");
  do d.setUTCDate(d.getUTCDate() + 1);
  while (d.getUTCDay() === 0 || d.getUTCDay() === 6);
  return d.toISOString().slice(0, 10);
}
