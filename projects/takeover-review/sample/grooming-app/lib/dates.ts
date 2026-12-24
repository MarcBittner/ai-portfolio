import { format } from "date-fns";

export function shortTime(value: string): string {
  return format(new Date(value), "EEE d MMM, HH:mm");
}

export function weekOf(value: string): string {
  return format(new Date(value), "RRRR-'W'II");
}
