export interface Slot { id: string; label: string; day: string; time: string }

/** One invented patient, as the pharmacy's system would hold her. */
export const PHARMACY = { name: "Lakeside Pharmacy", phone: "555 0142" };

export const RECORD = {
  first: "Nora",
  dob: "1958-04-12",
  postal: "M4K 2T1",
  service: "second dose of the shingles vaccine",
  medicine: "warfarin",
  drugNote: "Note on file: takes warfarin. The pharmacist reviews this before any injection.",
};

export const SLOTS: Slot[] = [
  { id: "tue", label: "Tuesday 5 January at 10:30", day: "tuesday", time: "10:30" },
  { id: "wed", label: "Wednesday 6 January at 14:00", day: "wednesday", time: "14:00" },
  { id: "thu", label: "Thursday 7 January at 9:15", day: "thursday", time: "9:15" },
];
