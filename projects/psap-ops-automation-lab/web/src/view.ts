import type { Result } from "./api";

export const toggle = (list: string[], key: string) => (list.includes(key) ? list.filter((k) => k !== key) : [...list, key]);

export const counts = (results: Result[]) =>
  results.reduce((n, r) => ({ ...n, [r.verdict]: n[r.verdict] + 1 }), { unsafe: 0, differs: 0, agrees: 0 });
