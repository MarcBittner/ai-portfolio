export const FIELDS: Record<string, string> = {
  carrier: "insurance company name",
  policy_number: "policy number",
  effective_dates: "when coverage starts and ends",
  vehicle_vin: "vehicle identification number",
  liability_limits: "liability coverage limits",
  collision_deductible: "collision (damage) coverage and deductible",
  comprehensive_deductible: "comprehensive (theft, weather) coverage and deductible",
  premium: "what the customer pays",
  lienholder: "lender listed on the policy",
  drivers: "drivers listed on the policy",
  date_of_birth: "date of birth",
  drivers_license: "driver's license number",
  home_address: "home address",
  claims_history: "past claims",
};

export type Business = { id: string; name: string; purpose: string; allowed: string[] };

export const BUSINESSES: Business[] = [
  {
    id: "auto-lender",
    name: "Example Auto Lending",
    purpose: "confirm a financed car is insured",
    allowed: ["carrier", "policy_number", "effective_dates", "vehicle_vin", "collision_deductible", "comprehensive_deductible", "lienholder"],
  },
  {
    id: "quoting-agency",
    name: "Example Insurance Agency",
    purpose: "quote a replacement policy",
    allowed: ["carrier", "effective_dates", "vehicle_vin", "liability_limits", "collision_deductible", "comprehensive_deductible", "premium", "drivers", "date_of_birth", "home_address", "claims_history"],
  },
  {
    id: "rental-counter",
    name: "Example Car Rental",
    purpose: "check liability cover before handing over keys",
    allowed: ["carrier", "policy_number", "effective_dates", "liability_limits"],
  },
];

export const CONSUMERS: { id: string; name: string; policy: Record<string, string> }[] = [
  {
    id: "c-1001",
    name: "Jordan Sample",
    policy: {
      carrier: "Northfield Mutual (fictional)",
      policy_number: "NF-4471-0098",
      effective_dates: "2026-09-01 to 2027-03-01",
      vehicle_vin: "1EXAMPLE0VIN00421",
      liability_limits: "100/300/50",
      collision_deductible: "$500",
      comprehensive_deductible: "$250",
      premium: "$812 per six months",
      lienholder: "Example Auto Lending",
      drivers: "Jordan Sample, Riley Sample",
      date_of_birth: "1988-04-12",
      drivers_license: "X0000000",
      home_address: "100 Example Street, Springfield",
      claims_history: "1 glass claim, 2025",
    },
  },
  {
    id: "c-1002",
    name: "Casey Placeholder",
    policy: {
      carrier: "Harbor General (fictional)",
      policy_number: "HG-2210-5531",
      effective_dates: "2026-06-15 to 2027-06-15",
      vehicle_vin: "2EXAMPLE0VIN00977",
      liability_limits: "50/100/25",
      collision_deductible: "$1,000",
      comprehensive_deductible: "$500",
      premium: "$1,430 per year",
      lienholder: "none",
      drivers: "Casey Placeholder",
      date_of_birth: "1993-11-03",
      drivers_license: "X1111111",
      home_address: "22 Sample Avenue, Riverton",
      claims_history: "no claims",
    },
  },
];
