export const EDITIONS = {
  us: { label: "US", lang: "en-US", timeZone: "America/New_York", city: "New York" },
  emea: { label: "EMEA", lang: "en-GB", timeZone: "Europe/London", city: "London" },
  asia: { label: "Asia", lang: "en-SG", timeZone: "Asia/Singapore", city: "Singapore" },
} as const;

export type Edition = keyof typeof EDITIONS;

export const EDITION_KEYS = Object.keys(EDITIONS) as Edition[];

export function isEdition(value: string): value is Edition {
  return Object.prototype.hasOwnProperty.call(EDITIONS, value);
}

export function formatDateline(iso: string, edition: Edition): string {
  const e = EDITIONS[edition];
  return new Intl.DateTimeFormat(e.lang, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: e.timeZone,
    timeZoneName: "short",
  }).format(new Date(iso));
}
