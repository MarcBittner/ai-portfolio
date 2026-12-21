export interface Sample {
  id: string;
  label: string;
  question: string;
}

export const SAMPLES: Sample[] = [
  {
    id: "penalty",
    label: "Out-of-network penalty & prior auth",
    question: "Where is the out-of-network penalty calculated, and which rule decides whether prior authorization is required?",
  },
  {
    id: "timeout",
    label: "Eligibility timeout behaviour",
    question: "What happens when the eligibility service times out?",
  },
  {
    id: "impact",
    label: "Impact: deductible reset at policy year boundary",
    question: "If we change how the deductible resets at the policy year boundary, what else is affected?",
  },
  {
    id: "lookup",
    label: "Procedure 99213: covered and fee",
    question: "Is procedure 99213 covered, and what is its fee?",
  },
  {
    id: "unsupported",
    label: "Unsupported question (refusal)",
    question: "What is the refund policy for cancelled gym memberships?",
  },
];
