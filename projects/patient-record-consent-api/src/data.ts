export const FIELDS: Record<string, string> = {
  demographics: "name, contact details and preferred language",
  insurance_member_id: "health plan member id",
  allergies: "allergies and reactions",
  medications: "current medications and doses",
  immunizations: "vaccines and dates",
  problem_list: "active diagnoses",
  lab_results: "recent lab results",
  imaging_reports: "imaging reports",
  visit_notes: "clinician visit notes",
  mental_health_notes: "mental health therapy notes",
  date_of_birth: "date of birth",
  ssn_last4: "last four digits of the social security number",
  home_address: "home address",
  billing_balance: "unpaid balance",
};

export type Business = { id: string; name: string; purpose: string; allowed: string[] };

export const BUSINESSES: Business[] = [
  {
    id: "pharmacy-app",
    name: "Example Pharmacy App",
    purpose: "fill a prescription safely",
    allowed: ["demographics", "insurance_member_id", "allergies", "medications", "immunizations", "date_of_birth"],
  },
  {
    id: "specialist-clinic",
    name: "Example Specialist Clinic",
    purpose: "prepare a referral visit",
    allowed: ["demographics", "allergies", "medications", "immunizations", "problem_list", "lab_results", "imaging_reports", "visit_notes", "date_of_birth", "insurance_member_id"],
  },
  {
    id: "caregiver-app",
    name: "Example Family Caregiver App",
    purpose: "help a relative keep appointments and take medication",
    allowed: ["demographics", "medications", "immunizations", "problem_list"],
  },
];

export const CONSUMERS: { id: string; name: string; record: Record<string, string> }[] = [
  {
    id: "c-1001",
    name: "Jordan Sample",
    record: {
      demographics: "Jordan Sample, 100 Example Street, English",
      insurance_member_id: "NF-4471-0098 (fictional plan)",
      allergies: "penicillin (hives)",
      medications: "lisinopril 10 mg daily",
      immunizations: "influenza 2025-10, tetanus 2021-03",
      problem_list: "hypertension",
      lab_results: "HbA1c 5.4 (2026-08)",
      imaging_reports: "chest x-ray 2024, clear",
      visit_notes: "2026-09 follow-up, blood pressure controlled",
      mental_health_notes: "private therapy notes (fictional)",
      date_of_birth: "1988-04-12",
      ssn_last4: "0000",
      home_address: "100 Example Street, Springfield",
      billing_balance: "$40",
    },
  },
  {
    id: "c-1002",
    name: "Casey Placeholder",
    record: {
      demographics: "Casey Placeholder, 22 Sample Avenue, Spanish",
      insurance_member_id: "HG-2210-5531 (fictional plan)",
      allergies: "none recorded",
      medications: "metformin 500 mg twice daily",
      immunizations: "influenza 2025-11",
      problem_list: "type 2 diabetes",
      lab_results: "HbA1c 7.1 (2026-07)",
      imaging_reports: "none",
      visit_notes: "2026-07 diabetes review",
      mental_health_notes: "none",
      date_of_birth: "1993-11-03",
      ssn_last4: "1111",
      home_address: "22 Sample Avenue, Riverton",
      billing_balance: "$0",
    },
  },
];
