const at = (iso: string) => new Date(`${iso}T00:00:00Z`);
const show = (iso: string, options: Intl.DateTimeFormatOptions) =>
  at(iso).toLocaleDateString("en-US", { timeZone: "UTC", ...options });

export const fullDay = (iso: string) => show(iso, { weekday: "long", month: "long", day: "numeric" });
export const monthDay = (iso: string) => show(iso, { month: "long", day: "numeric" });
