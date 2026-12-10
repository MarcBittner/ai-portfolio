export const FIELDS = ["deedType", "grantor", "grantee", "parcelId", "deedDate", "price"] as const;
export type Field = (typeof FIELDS)[number];
export const LABEL: Record<Field, string> = { deedType: "Deed type", grantor: "Seller (grantor)", grantee: "New owner (grantee)", parcelId: "Parcel number", deedDate: "Date", price: "Price" };
export type Values = Partial<Record<Field, string>>;

export type FieldResult = {
  field: Field;
  value: string | null;
  confidence: number;
  notes: string[];
  suggestion?: string;
};

export type Parcel = { parcelId: string; owner: string; address: string };

export type Reading = {
  fields: FieldResult[];
  flags: string[];
  status: "ready" | "review";
};

export type Transfer = Reading & {
  id: string;
  title: string;
  text: string;
  reader: string;
  decision: null | { action: "approved" | "returned"; note: string; changed: Field[] };
};
