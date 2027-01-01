import { isMap, isScalar, isSeq, parseDocument, type Node } from "yaml";
import { InputError, type Edit } from "./types.ts";

export interface Leaf {
  path: (string | number)[];
  value: string;
  line: number;
}

export interface Obj {
  doc: number;
  kind: string;
  name: string;
  spec: Record<string, any>;
  body: Record<string, any>;
  leaves: Leaf[];
  template?: string;
  line: number;
}

interface Chunk {
  text: string;
  /** zero-based line of the first line of the chunk */
  line: number;
}

const split = (text: string): Chunk[] => {
  const out: Chunk[] = [];
  let at = 0;
  for (const part of text.replace(/\r\n/g, "\n").split(/^---[ \t]*$/m)) {
    out.push({ text: part, line: at });
    at += part.split("\n").length - 1;
  }
  return out;
};

function walk(node: unknown, path: (string | number)[], visit: (n: Node, v: unknown, p: (string | number)[]) => void): void {
  if (isMap(node)) for (const i of node.items) walk(i.value, [...path, String((i.key as any)?.value ?? i.key)], visit);
  else if (isSeq(node)) node.items.forEach((n, i) => walk(n, [...path, i], visit));
  else if (isScalar(node)) visit(node, node.value, path);
}

export function parseManifests(file: "running" | "candidate", text: string): Obj[] {
  const out: Obj[] = [];
  split(text).forEach((chunk, doc) => {
    const parsed = parseDocument(chunk.text);
    const lineOf = (offset: number) => chunk.line + chunk.text.slice(0, offset).split("\n").length;
    const bad = parsed.errors[0];
    if (bad) throw new InputError(file, `This is not valid YAML: ${bad.message.split("\n")[0]}`, lineOf(bad.pos[0]));
    const body = parsed.toJS();
    if (body === null || body === undefined) return;
    const template = /^# Source: (.+)$/m.exec(chunk.text)?.[1];
    const first = lineOf(chunk.text.search(/^[^#\s]/m));
    const add = (b: any, root: unknown, prefix: (string | number)[]) => {
      if (typeof b !== "object" || b === null || typeof b.kind !== "string" || typeof b.metadata?.name !== "string")
        throw new InputError(file, "Each document needs a kind and a metadata.name.", first);
      const leaves: Leaf[] = [];
      walk(root, prefix, (n, v, path) => {
        if (v !== null && v !== undefined) leaves.push({ path, value: String(v), line: lineOf(n.range?.[0] ?? 0) });
      });
      out.push({ doc, kind: b.kind, name: b.metadata.name, body: b, spec: b.spec ?? {}, leaves, template, line: first });
    };
    if (body.kind === "List" && Array.isArray(body.items)) {
      const items = parsed.get("items");
      body.items.forEach((b: any, i: number) => add(b, isSeq(items) ? items.items[i] : null, ["items", i]));
    } else add(body, parsed.contents, []);
  });
  if (!out.length) throw new InputError(file, "No Kubernetes objects found. Paste the output of `helm template`.");
  return out;
}

/** Changes single values and leaves the rest of the text as it is, comments included. */
export function applyEdits(text: string, edits: Edit[]): string {
  const chunks = split(text).map((c) => c.text);
  for (const e of edits) {
    walk(parseDocument(chunks[e.doc]).contents, [], (n, _v, path) => {
      if (path.join("\0") !== e.path.join("\0") || !n.range) return;
      const [from, to] = n.range;
      chunks[e.doc] = chunks[e.doc].slice(0, from) + chunks[e.doc].slice(from, to).replace(e.from, () => e.to) + chunks[e.doc].slice(to);
    });
  }
  return chunks.join("---");
}

export type Phase = "PreSync" | "Sync" | "PostSync";

export interface Step {
  phase: Phase;
  wave: number;
  objects: Obj[];
}

const ann = (o: Obj): Record<string, string> => o.body.metadata?.annotations ?? {};
const list = (s: unknown) => String(s ?? "").split(",").map((x) => x.trim()).filter(Boolean);

/** Where Argo CD puts an object, or null when a sync does not run it (test and failure hooks). */
export function place(o: Obj): { phase: Phase; wave: number } | null {
  const a = ann(o);
  const argo = list(a["argocd.argoproj.io/hook"]);
  const helm = list(a["helm.sh/hook"]);
  const wave = Number(a["argocd.argoproj.io/sync-wave"] ?? (argo.length ? 0 : (a["helm.sh/hook-weight"] ?? 0))) || 0;
  const known: Record<string, Phase> = {
    PreSync: "PreSync", Sync: "Sync", PostSync: "PostSync",
    "pre-install": "PreSync", "pre-upgrade": "PreSync", "crd-install": "PreSync",
    "post-install": "PostSync", "post-upgrade": "PostSync",
  };
  // Argo CD ignores Helm hooks on an object that carries its own hook annotation.
  const hooks = argo.length ? argo : helm;
  if (!hooks.length) return { phase: "Sync", wave };
  const phase = hooks.map((h) => known[h]).find(Boolean);
  return phase ? { phase, wave } : null;
}

const PHASES: Phase[] = ["PreSync", "Sync", "PostSync"];

export function syncSteps(objects: Obj[]): Step[] {
  const steps: Step[] = [];
  for (const o of objects) {
    const p = place(o);
    if (!p) continue;
    let s = steps.find((x) => x.phase === p.phase && x.wave === p.wave);
    if (!s) steps.push((s = { ...p, objects: [] }));
    s.objects.push(o);
  }
  return steps.sort((a, b) => PHASES.indexOf(a.phase) - PHASES.indexOf(b.phase) || a.wave - b.wave);
}

/** The pod template of a workload and its path inside the object. */
export function podOf(o: Obj): Record<string, any> | null {
  if (o.kind === "Pod") return o.spec;
  if (o.kind === "CronJob") return o.spec.jobTemplate?.spec?.template?.spec ?? null;
  return o.spec.template?.spec ?? null;
}

export const containers = (pod: Record<string, any>): any[] =>
  [...(pod.initContainers ?? []), ...(pod.containers ?? [])].filter((c) => c && typeof c === "object");

export interface Image {
  registry: string;
  repository: string;
  tag?: string;
  digest?: string;
}

export function parseImage(ref: string): Image {
  const [name, digest] = ref.split("@");
  const slash = name.indexOf("/");
  const host = slash > 0 && /[.:]|^localhost$/.test(name.slice(0, slash)) ? name.slice(0, slash) : "";
  const rest = host ? name.slice(slash + 1) : name;
  const colon = rest.lastIndexOf(":");
  const tag = colon > 0 ? rest.slice(colon + 1) : undefined;
  return { registry: host || "docker.io", repository: colon > 0 ? rest.slice(0, colon) : rest, tag: tag ?? (digest ? undefined : "latest"), digest };
}

export const LONG_LIVED = new Set(["Deployment", "StatefulSet", "DaemonSet", "CronJob", "Rollout"]);

/** What code runs, without the registry it is pulled from. */
export const codeOf = (o: Obj): string =>
  containers(podOf(o) ?? {})
    .map((c) => {
      const i = parseImage(String(c.image ?? ""));
      return `${i.repository}:${i.digest ?? i.tag}`;
    })
    .join(" ");

export function isMigrationJob(o: Obj): boolean {
  if (o.kind !== "Job") return false;
  return containers(podOf(o) ?? {}).some((c) =>
    /flyway|migrat|liquibase/i.test([c.image, ...(c.command ?? []), ...(c.args ?? [])].join(" ")),
  );
}

export function releaseName(objects: Obj[], fallback: string): string {
  const count = new Map<string, number>();
  for (const o of objects) {
    const v = o.body.metadata?.labels?.["app.kubernetes.io/version"];
    if (v) count.set(String(v), (count.get(String(v)) ?? 0) + 1);
  }
  return [...count].sort((a, b) => b[1] - a[1])[0]?.[0] ?? fallback;
}
