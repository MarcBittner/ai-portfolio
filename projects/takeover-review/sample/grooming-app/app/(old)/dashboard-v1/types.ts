export type Range = "day" | "week" | "month";

export interface Point {
  label: string;
  value: number;
}

export interface Series {
  name: string;
  color: string;
  points: Point[];
}

export interface Filter {
  range: Range;
  groomer: string | null;
  species: string[];
}
