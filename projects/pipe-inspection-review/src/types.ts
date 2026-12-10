export const DEFECT_TYPES = ["crack", "roots", "deposit", "joint_offset"] as const;
export type DefectType = (typeof DEFECT_TYPES)[number];

export type Point = { x: number; y: number };

export type Segment = {
  id: string;
  street: string;
  from: Point;
  to: Point;
  lengthM: number;
  diameterMm: number;
  material: "clay" | "concrete" | "PVC";
  laid: number;
  seed: number;
};

export type Box = { x: number; y: number; w: number; h: number };

export type Detection = Box & { type: DefectType; confidence: number; grade: number };

export type ReviewStatus = "unreviewed" | "confirmed" | "relabelled" | "rejected";

export type Finding = Detection & {
  id: string;
  segmentId: string;
  atM: number;
  aiType: DefectType;
  status: ReviewStatus;
};

export type Risk = { likelihood: number; consequence: number; score: number; band: "high" | "medium" | "low" | "none"; reasons: string[] };

export type SegmentView = Omit<Segment, "seed"> & { risk: Risk; findings: number; unreviewed: number };

export type ClassScore = { type: DefectType; labelled: number; found: number; correct: number; precision: number; recall: number };

export type Brief = { text: string; writtenBy: "model" | "template"; model?: string; rejected?: string };
