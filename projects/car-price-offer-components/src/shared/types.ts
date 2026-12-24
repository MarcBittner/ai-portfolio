export interface Vehicle { id: string; name: string; trim: string; msrp: number }
export interface Area { id: string; name: string }
export interface Program { id: string; name: string; memberSaving: number; color: string }
export interface Bin { from: number; to: number; count: number }
export type Rating = "GREAT" | "FAIR" | "ABOVE";
export interface Offer {
  id: string; dealer: string; miles: number; price: number; memberPrice: number;
  rating: Rating; underMsrp: number; published: boolean;
}
export interface Market {
  vehicle: Vehicle; area: Area; program: Program; sales: number;
  median: number; low: number; high: number; bins: Bin[]; offers: Offer[];
}
export const money = (n: number) => (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString("en-US");
