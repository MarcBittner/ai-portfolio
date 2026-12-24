export class InputError extends Error {}

const MI: Record<string, number> = {
  "": 1 / 1048576, k: 1e3 / 1048576, M: 1e6 / 1048576, G: 1e9 / 1048576, T: 1e12 / 1048576,
  Ki: 1 / 1024, Mi: 1, Gi: 1024, Ti: 1048576,
};

/** CPU in millicores. */
export function cpu(q: unknown): number {
  const m = /^(\d+(?:\.\d+)?)(m?)$/.exec(String(q ?? 0).trim());
  if (!m) throw new InputError(`"${q}" is not a CPU quantity such as 250m or 2`);
  return m[2] ? Number(m[1]) : Number(m[1]) * 1000;
}

/** Memory in MiB. */
export function mem(q: unknown): number {
  const m = /^(\d+(?:\.\d+)?)([kMGT]|[KMGT]i)?$/.exec(String(q ?? 0).trim());
  if (!m) throw new InputError(`"${q}" is not a memory quantity such as 512Mi or 2Gi`);
  return Number(m[1]) * MI[m[2] ?? ""];
}

export const cores = (m: number) => {
  const n = Number((m / 1000).toFixed(1));
  return `${n} ${n === 1 ? "core" : "cores"}`;
};
export const messageOf = (e: unknown) =>
  e instanceof InputError ? e.message : "A field is missing or has the wrong type, so Kubernetes would not accept this.";

/** The first line of a YAML error, without the parser's own trouble. */
export const yamlProblem = (message: string) =>
  /call stack/.test(message) ? "the lists or maps are nested too deeply" : message.split("\n")[0];
export const usd = (n: number) => `${n < -0.5 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
