export type Evidence = "police-report" | "photos" | "repair-estimate" | "witness" | "dashcam";
export type ClaimCase = {
  id: string;
  lossDate: string;
  state: string;
  description: string;
  paid: number;
  deductible: number;
  tortCarrier: string;
  tortCarrierSignatory: boolean;
  tortPolicyLimit: number;
  insuredFaultPct: number;
  evidence: Evidence[];
  status: "open" | "demand-sent";
};

export const TODAY = "2026-12-20";

export const SOL_YEARS: Record<string, number> = { CA: 2, TX: 2, NY: 3, FL: 2, IL: 2, OH: 2 };

export function seedCases(): ClaimCase[] {
  return [
    { id: "C-1001", lossDate: "2025-01-15", state: "CA", description: "Rear-ended at a red light; insured was stopped, the other driver admitted looking at a phone.", paid: 14820, deductible: 500, tortCarrier: "Northfield Mutual", tortCarrierSignatory: true, tortPolicyLimit: 50000, insuredFaultPct: 0, evidence: ["police-report", "photos", "repair-estimate", "witness"], status: "open" },
    { id: "C-1002", lossDate: "2024-12-28", state: "TX", description: "Two cars merging; each driver says the other moved over.", paid: 9240, deductible: 1000, tortCarrier: "Lone Star Casualty", tortCarrierSignatory: true, tortPolicyLimit: 30000, insuredFaultPct: 50, evidence: ["photos", "repair-estimate"], status: "open" },
    { id: "C-1003", lossDate: "2025-08-02", state: "NY", description: "Water damage from the upstairs unit's failed washing machine hose.", paid: 38600, deductible: 2500, tortCarrier: "Harbor Property Group", tortCarrierSignatory: false, tortPolicyLimit: 100000, insuredFaultPct: 0, evidence: ["photos", "repair-estimate", "witness"], status: "open" },
    { id: "C-1004", lossDate: "2025-03-19", state: "FL", description: "Parked car struck by a delivery van that left the scene; plate caught on a dashcam.", paid: 6730, deductible: 500, tortCarrier: "Gulfstream Commercial", tortCarrierSignatory: true, tortPolicyLimit: 25000, insuredFaultPct: 0, evidence: ["dashcam", "photos", "repair-estimate"], status: "open" },
    { id: "C-1005", lossDate: "2025-06-11", state: "IL", description: "Insured ran a stop sign and hit a trailer; the other driver was also speeding.", paid: 21400, deductible: 1000, tortCarrier: "Prairie State Mutual", tortCarrierSignatory: true, tortPolicyLimit: 20000, insuredFaultPct: 70, evidence: ["police-report"], status: "open" },
    { id: "C-1006", lossDate: "2025-10-30", state: "OH", description: "Hail damage to a roof; no third party involved.", paid: 17900, deductible: 1500, tortCarrier: "none", tortCarrierSignatory: false, tortPolicyLimit: 0, insuredFaultPct: 0, evidence: ["photos"], status: "open" },
    { id: "C-1007", lossDate: "2025-04-08", state: "CA", description: "Tow truck dropped the insured vehicle during a recovery.", paid: 126000, deductible: 1000, tortCarrier: "Pacific Rim Underwriters", tortCarrierSignatory: true, tortPolicyLimit: 1000000, insuredFaultPct: 0, evidence: ["photos", "repair-estimate", "witness", "dashcam"], status: "open" },
  ];
}
