export interface Meta {
  variables: { key: string; label: string }[];
  questions: { key: string; text: string }[];
}
export interface Run {
  id: number;
  created_at: string;
  variables: string[];
  cap: number;
  iterations: number;
  max_gap: number;
  design_effect: number;
  effective_n: number;
  min_weight: number;
  max_weight: number;
}
export interface FullRun extends Run {
  n: number;
  results: { key: string; question: string; unweighted: number; weighted: number; margin: number }[];
  composition: { variable: string; label: string; level: string; population: number; sample: number; weighted: number }[];
}
export interface Outreach {
  sql: string;
  rows: { region: string; age_group: string; respondents: number; share_yes: number; population_share: number }[];
}
