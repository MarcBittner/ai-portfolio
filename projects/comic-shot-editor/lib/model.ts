export const SHOTS = ["wide", "medium", "close"] as const;
export const SETTINGS = ["rooftop at dusk", "arcade", "classroom", "night forest"] as const;
export const MOODS = ["calm", "happy", "shocked", "angry", "sad"] as const;
export const BUBBLES = ["speech", "thought", "shout"] as const;
export const CAST = [
  { id: "mika", name: "Mika", hair: "#e0567a", shirt: "#3b5bdb" },
  { id: "ren", name: "Ren", hair: "#2b2b3a", shirt: "#2f9e44" },
  { id: "byte", name: "Byte", hair: "#f0a020", shirt: "#7048e8" },
] as const;

export type Shot = (typeof SHOTS)[number];
export type Setting = (typeof SETTINGS)[number];
export type Mood = (typeof MOODS)[number];
export type BubbleKind = (typeof BUBBLES)[number];
export type CharacterId = (typeof CAST)[number]["id"];

export interface Actor { who: CharacterId; mood: Mood }
export interface Line { who: CharacterId; kind: BubbleKind; text: string }
export interface Panel { id: string; shot: Shot; setting: Setting; cast: Actor[]; lines: Line[] }
export interface Comic { title: string; panels: Panel[] }

export const LIMITS = { panels: 24, cast: 2, lines: 3, text: 240, title: 80, readable: 90 } as const;

export const nameOf = (who: CharacterId): string => CAST.find((c) => c.id === who)!.name;
