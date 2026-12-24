import type { FileName, Files } from "./week";

const raw = import.meta.glob("./sample/*.csv", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
export const SAMPLE = Object.fromEntries(
  Object.entries(raw).map(([path, text]) => [path.replace(/^.*\/|\.csv$/g, "") as FileName, text]),
) as Files;
