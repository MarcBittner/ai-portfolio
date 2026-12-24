export interface Partner {
  id: string;
  name: string;
  /** Ownership share, in hundredths of a percent, from which a person must be identified. */
  thresholdBps: number;
  agreement: string;
}

export const PARTNERS: Record<string, Partner> = {
  harbor: { id: "harbor", name: "Harbor Till", thresholdBps: 2500, agreement: "Brokerage agreement, version 4" },
  slate: { id: "slate", name: "Slate & Rowan", thresholdBps: 1000, agreement: "Investment account terms, version 2" },
};
