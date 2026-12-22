export interface Property {
  id: string;
  address: string;
  rent: number;
  tenant: string;
  history: string[];
}

export const PROPERTIES: Property[] = [
  { id: "P-101", address: "Flat 2, 14 Alder Row", rent: 1250, tenant: "R. Okafor",
    history: ["boiler serviced 3 months ago", "kitchen tap replaced last year", "rent paid on time for 14 months"] },
  { id: "P-102", address: "7 Mill Lane", rent: 1600, tenant: "J. Petrov",
    history: ["leak under bath reported 5 weeks ago, plumber visited", "one late rent payment"] },
  { id: "P-103", address: "Flat 9, Kestrel Court", rent: 950, tenant: "vacant",
    history: ["listed 12 days ago", "two viewings held"] },
];

export const property = (id: string): Property | undefined => PROPERTIES.find((p) => p.id === id);
