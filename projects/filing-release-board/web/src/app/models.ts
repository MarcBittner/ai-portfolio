export interface Developer { id: string; name: string; skills: string[]; days: number }
export interface WorkItem {
  id: string; title: string; kind: string; area: string; skill: string; devDays: number; qaDays: number;
  criteriaAgreed: boolean; dependsOn: string | null; vendor: string | null; vendorReady: boolean; reviewed: boolean; tested: boolean;
}
export interface Defect { id: string; itemId: string; title: string; severity: string; open: boolean }
export interface Board {
  team: string; release: string; shipDate: string; qaDays: number; rollbackPlan: string;
  developers: Developer[]; items: WorkItem[]; defects: Defect[]; decision: { call: string; note: string; at: string } | null;
}
export interface PlanRow { itemId: string; committed: boolean; developerId: string | null; reason: string }
export interface View {
  board: Board;
  plan: PlanRow[];
  loads: { developerId: string; days: number; planned: number }[];
  readiness: { blockers: string[]; risks: string[] };
}
export interface Row { item: WorkItem; plan: PlanRow; developer: string; stage: string; defects: Defect[] }
