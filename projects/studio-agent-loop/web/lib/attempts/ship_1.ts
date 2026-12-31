export function nextShipDate(orderDate: string): string {
  const d = new Date(orderDate + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}
