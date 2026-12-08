export const FIELDS = ["cas", "purity_pct", "h_codes", "storage_temp_c", "volume_ml", "max_pressure_bar", "wetted_material"] as const;
export type Field = (typeof FIELDS)[number];
export type Values = Partial<Record<Field, string | null>>;

export interface Doc {
  id: string;
  title: string;
  kind: "reagent" | "equipment";
  text: string;
  gold: Values;
}

export interface Span { start: number; end: number }
export interface Hit { value: string; span: Span }
export type Extraction = Partial<Record<Field, Hit>>;
