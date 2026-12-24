import type { Series } from "./types";

export const revenue: Series = {
  name: "Revenue",
  color: "#4f46e5",
  points: [
    { label: "Mon", value: 410 },
    { label: "Tue", value: 380 },
    { label: "Wed", value: 520 },
    { label: "Thu", value: 610 },
    { label: "Fri", value: 740 },
    { label: "Sat", value: 980 },
    { label: "Sun", value: 0 },
  ],
};

export const bookings: Series = {
  name: "Bookings",
  color: "#059669",
  points: [
    { label: "Mon", value: 6 },
    { label: "Tue", value: 5 },
    { label: "Wed", value: 8 },
    { label: "Thu", value: 9 },
    { label: "Fri", value: 11 },
    { label: "Sat", value: 14 },
    { label: "Sun", value: 0 },
  ],
};

export const noShows: Series = {
  name: "No-shows",
  color: "#dc2626",
  points: [
    { label: "Mon", value: 1 },
    { label: "Tue", value: 0 },
    { label: "Wed", value: 2 },
    { label: "Thu", value: 1 },
    { label: "Fri", value: 0 },
    { label: "Sat", value: 3 },
    { label: "Sun", value: 0 },
  ],
};
