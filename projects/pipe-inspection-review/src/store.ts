import { SEGMENTS } from "./city";
import { detect } from "./detect";
import { renderFrame, W } from "./frames";
import { distanceTo } from "./geo";
import type { DefectType, Finding, Risk, Segment, SegmentView } from "./types";

export function score(segment: Segment, findings: Finding[]): Risk {
  const kept = findings.filter((f) => f.status !== "rejected");
  const reasons: string[] = [];
  if (!kept.length) return { likelihood: 0, consequence: 0, score: 0, band: "none", reasons: ["no defects kept"] };
  const worst = Math.max(...kept.map((f) => f.grade));
  reasons.push(`worst defect grade ${worst} of 5`);
  let consequence = 1;
  if (segment.diameterMm >= 450) {
    consequence += 2;
    reasons.push(`${segment.diameterMm} mm trunk main`);
  } else if (segment.diameterMm >= 300) {
    consequence += 1;
    reasons.push(`${segment.diameterMm} mm collector`);
  }
  const creek = distanceTo(segment, "creek");
  if (creek <= 60) {
    consequence += 1;
    reasons.push(`${creek} m from the creek`);
  }
  const school = distanceTo(segment, "school");
  if (school <= 100) {
    consequence += 1;
    reasons.push(`${school} m from the school`);
  }
  const total = worst * consequence;
  return { likelihood: worst, consequence, score: total, band: total >= 12 ? "high" : total >= 6 ? "medium" : "low", reasons };
}

export class Store {
  private findings = new Map<string, Finding[]>();

  constructor() {
    this.reset();
  }

  reset(): void {
    for (const s of SEGMENTS) {
      const detections = detect(renderFrame(s.seed).rgb);
      this.findings.set(
        s.id,
        detections.map((d, i) => ({
          ...d,
          id: `${s.id}-${i + 1}`,
          segmentId: s.id,
          atM: Math.round(((d.x + d.w / 2) / W) * s.lengthM * 10) / 10,
          aiType: d.type,
          status: "unreviewed",
        })),
      );
    }
  }

  segment(id: string): Segment | undefined {
    return SEGMENTS.find((s) => s.id === id);
  }

  findingsFor(segmentId: string): Finding[] {
    return this.findings.get(segmentId) ?? [];
  }

  view(s: Segment): SegmentView {
    const { seed: _seed, ...rest } = s;
    const all = this.findingsFor(s.id);
    return { ...rest, risk: score(s, all), findings: all.filter((f) => f.status !== "rejected").length, unreviewed: all.filter((f) => f.status === "unreviewed").length };
  }

  review(findingId: string, action: "confirm" | "reject" | "relabel", type?: DefectType): Finding | undefined {
    for (const list of this.findings.values()) {
      const f = list.find((x) => x.id === findingId);
      if (!f) continue;
      if (action === "reject") f.status = "rejected";
      else if (action === "relabel" && type && type !== f.aiType) {
        f.type = type;
        f.status = "relabelled";
      } else {
        f.type = f.aiType;
        f.status = "confirmed";
      }
      return f;
    }
    return undefined;
  }
}
