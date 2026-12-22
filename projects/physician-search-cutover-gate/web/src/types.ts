export interface DraftSummary { id: string; title: string; status: string }
export interface Meta { drafts: DraftSummary[]; specialties: string[]; states: string[]; today: string; legacy: string }
export interface Difference { id: number; name: string; side: string; rule: string; why: string }
export interface SearchResult { name: string; old: number; new: number; differences: Difference[] }
export interface Review {
  draft: string; title: string; status: string; rules: Record<string, string>;
  findings: { rule: string; text: string }[]; searches: SearchResult[];
  intended: number; procedure: string; note: string;
}
export interface Physician {
  id: number; last_name: string; first_name: string; degree: string; specialty: string;
  stage: string; finish_year: number | null; home_state: string; needs_visa: number; reason?: string;
}
export interface Found { rows: Physician[]; old_count: number; withheld: Physician[] }
