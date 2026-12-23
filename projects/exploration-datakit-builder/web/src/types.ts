export interface Hole { hole_id: string; prospect: string; easting: number; northing: number }
export interface Held { id: number; row: number; raw: Record<string, string>; reason: string }
export interface Mapping { source: string; field: string; target: string; change: string }
export interface SourceFile {
  slug: string; name: string; sender: string; loaded: boolean; rows_in: number; accepted: number;
  mapping: Mapping[]; preview: string[]; held: Held[];
}
export interface State { holes: Hole[]; files: SourceFile[] }
export interface Spec {
  element: string; prospect: string; min_pct?: number; min_depth?: number; max_depth?: number;
  west?: number; east?: number; south?: number; north?: number;
}
export interface Row {
  hole_id: string; from_m: number; to_m: number; sample_id: string; cu_pct: number | null; co_pct: number | null;
  ni_pct: number | null; source_file: string; source_row: number; flags: string;
}
export interface Kit {
  intervals: number; holes: number; metres: number; mean_pct: number | null; best: Record<string, number>;
  held_rows: number; waiting_files: string[]; rows: Row[];
}
export interface Hit {
  hole_id: string; prospect: string; depth_m: number; author: string; text: string; matched: string[];
}
