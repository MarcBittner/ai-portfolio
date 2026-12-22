export const hours = (minutes: number) => `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} min`;

export const percent = (part: number, whole: number) => (whole ? Math.round((100 * part) / whole) : 0);

export const signed = (n: number) => (n > 0 ? `+${n}` : String(n));
