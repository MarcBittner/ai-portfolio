export interface Customer {
  id: string;
  full_name: string;
  email: string | null;
  phone: string | null;
}

export interface Pet {
  id: string;
  customer_id: string;
  name: string;
  species: "dog" | "cat" | "rabbit";
  weight_kg: number | null;
}

export interface Appointment {
  id: string;
  salon_id: string;
  pet_id: string;
  starts_at: string;
  ends_at: string;
  status: "booked" | "done" | "cancelled";
}

export interface Invoice {
  id: string;
  salon_id: string;
  number: string;
  status: "open" | "paid" | "void";
  issued_on: string;
}
