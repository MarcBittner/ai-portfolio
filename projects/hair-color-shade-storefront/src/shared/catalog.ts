export type Tone = "cool" | "neutral" | "warm";
export type Family = "black" | "brown" | "red" | "blonde";

export interface Shade {
  id: string;
  name: string;
  level: number;
  family: Family;
  tone: Tone;
  hex: string;
  gray: "full" | "blend";
  cents: number;
}

const shade = (id: string, name: string, level: number, family: Family, tone: Tone, hex: string, gray: Shade["gray"] = "full"): Shade =>
  ({ id, name, level, family, tone, hex, gray, cents: 3200 });

export const SHADES: Shade[] = [
  shade("ink-black", "Ink Black", 1, "black", "cool", "#14121a"),
  shade("soft-black", "Soft Black", 2, "black", "neutral", "#221a18"),
  shade("espresso", "Espresso", 3, "brown", "neutral", "#35231b"),
  shade("cool-cocoa", "Cool Cocoa", 4, "brown", "cool", "#463530"),
  shade("chestnut", "Chestnut", 4, "brown", "warm", "#57301f"),
  shade("walnut", "Walnut", 5, "brown", "neutral", "#5d4233"),
  shade("caramel-brown", "Caramel Brown", 6, "brown", "warm", "#7d5030"),
  shade("ash-brown", "Ash Brown", 6, "brown", "cool", "#6e5a4c"),
  shade("garnet", "Garnet", 4, "red", "cool", "#5a1a28"),
  shade("copper", "Copper", 6, "red", "warm", "#99461f"),
  shade("auburn", "Auburn", 5, "red", "warm", "#6f2b1c"),
  shade("dark-blonde", "Dark Blonde", 7, "blonde", "neutral", "#967251"),
  shade("honey", "Honey Blonde", 8, "blonde", "warm", "#bd8f55"),
  shade("sand", "Sand Blonde", 8, "blonde", "neutral", "#b59a75", "blend"),
  shade("pearl", "Pearl Blonde", 9, "blonde", "cool", "#c9b89c", "blend"),
];

export const findShade = (id: string) => SHADES.find((s) => s.id === id);
export const money = (cents: number) => `$${(cents / 100).toFixed(2)}`;
