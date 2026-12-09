export const CATEGORIES = ["safety", "access", "plumbing", "climate", "appliance", "wifi", "cleaning", "billing", "question"] as const;
export type Category = (typeof CATEGORIES)[number];
export type Urgency = "emergency" | "same_day" | "next_turnover" | "none";

export type Home = { id: string; name: string; caretaker: string; occupied: boolean; checkout: string };
export const HOMES: Home[] = [
  { id: "H-12", name: "Cedar Loft", caretaker: "Caretaker A", occupied: true, checkout: "Friday" },
  { id: "H-27", name: "Dune House", caretaker: "Caretaker B", occupied: true, checkout: "Sunday" },
  { id: "H-31", name: "Alder Cabin", caretaker: "Caretaker C", occupied: false, checkout: "-" },
];

export type Message = { id: string; homeId: string; text: string };

export type Reading = { category: Category; summary: string; evidence: string; reply: string };

export type Decision = {
  category: Category;
  urgency: Urgency;
  respondWithin: string;
  assignee: string;
  needsApproval: boolean;
  reply: string;
  notes: string[];
};

export type WorkOrder = Message & Decision & {
  summary: string;
  evidence: string;
  status: "awaiting_approval" | "dispatched" | "answered";
  source: string;
  attempts: number;
};
