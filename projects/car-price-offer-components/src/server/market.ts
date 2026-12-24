import type { Bin, Market, Rating } from "../shared/types";
import { areas, ceilingPrice, dealers, floorPrice, listPrice, localSales, programs, vehicles } from "./data";

// Published offers are kept per visitor so one visitor's edits never show to another.
const published = new Map<string, Map<string, number>>();
const MAX_VISITORS = 500;

const find = <T extends { id: string }>(list: T[], id: string, what: string): T => {
  const hit = list.find((x) => x.id === id);
  if (!hit) throw new Error(`Unknown ${what}`);
  return hit;
};

export function rate(price: number, sales: number[]): Rating {
  const share = sales.filter((s) => s < price).length / sales.length;
  return share <= 0.35 ? "GREAT" : share <= 0.65 ? "FAIR" : "ABOVE";
}

export function histogram(sales: number[], count = 14): Bin[] {
  const low = sales[0];
  const width = Math.ceil((sales[sales.length - 1] - low + 1) / count / 50) * 50;
  const bins = Array.from({ length: count }, (_, i) => ({ from: low + i * width, to: low + (i + 1) * width, count: 0 }));
  for (const s of sales) bins[Math.min(count - 1, Math.floor((s - low) / width))].count++;
  return bins;
}

export function market(visitor: string, vehicleId: string, areaId: string, programId: string): Market {
  const vehicle = find(vehicles, vehicleId, "vehicle");
  const area = find(areas, areaId, "area");
  const program = find(programs, programId, "program");
  const sales = localSales(vehicle, areaId);
  const offers = dealers.map((d) => {
    const own = published.get(visitor)?.get(`${vehicleId}:${areaId}:${d.id}`);
    const price = own ?? listPrice(vehicle, areaId, d.spread);
    const memberPrice = price - program.memberSaving;
    return { id: d.id, dealer: d.name, miles: d.miles, price, memberPrice, rating: rate(memberPrice, sales), underMsrp: vehicle.msrp - memberPrice, published: own !== undefined };
  });
  const mid = sales.length >> 1;
  return {
    vehicle, area, program, sales: sales.length, median: Math.round((sales[mid - 1] + sales[mid]) / 2),
    low: sales[0], high: sales[sales.length - 1], bins: histogram(sales),
    offers: offers.sort((a, b) => a.price - b.price),
  };
}

export function publish(visitor: string, vehicleId: string, areaId: string, dealerId: string, price: number): void {
  const vehicle = find(vehicles, vehicleId, "vehicle");
  find(areas, areaId, "area");
  find(dealers, dealerId, "dealer");
  const [floor, ceiling] = [floorPrice(vehicle), ceilingPrice(vehicle)];
  if (price < floor || price > ceiling) throw new Error(`Offer must be between $${floor.toLocaleString("en-US")} and $${ceiling.toLocaleString("en-US")}`);
  const mine = published.get(visitor) ?? new Map<string, number>();
  mine.set(`${vehicleId}:${areaId}:${dealerId}`, price);
  published.delete(visitor);
  published.set(visitor, mine);
  if (published.size > MAX_VISITORS) published.delete(published.keys().next().value as string);
}
