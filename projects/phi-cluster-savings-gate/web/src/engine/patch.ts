import { stringify } from "yaml";
import { InputError } from "./quantity";

// Untyped on purpose: these are whole Kubernetes objects, and fields this tool does not read must survive.
export type Obj = Record<string, any>;

// Lists that Kubernetes merges by a key. Every other list is replaced as a whole.
const MERGE_KEY: Record<string, string> = {
  containers: "name", initContainers: "name", volumes: "name", env: "name", imagePullSecrets: "name",
  volumeMounts: "mountPath", ports: "containerPort", topologySpreadConstraints: "topologyKey",
};

const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

/** Strategic merge patch. `keepNull` keeps deletions, for joining two patches into one. */
export function mergePatch(base: any, patch: any, keepNull = false, field = ""): any {
  if (Array.isArray(patch)) {
    const key = MERGE_KEY[field];
    if (!key || !Array.isArray(base) || !patch.every((p) => isObj(p) && p[key] !== undefined)) return patch;
    const out = [...base];
    for (const item of patch) {
      const at = out.findIndex((b) => b?.[key] === item[key]);
      if (at < 0) out.push(item);
      else out[at] = mergePatch(out[at], item, keepNull);
    }
    return out;
  }
  if (!isObj(patch)) return patch;
  const out: Obj = isObj(base) ? { ...base } : {};
  for (const [k, v] of Object.entries(patch)) {
    if (v === null && !keepNull) delete out[k];
    else out[k] = mergePatch(out[k], v, keepNull, k);
  }
  return out;
}

export const refOf = (d: Obj) =>
  `${d.kind} ${["Node", "PriorityClass", "Namespace"].includes(d.kind) ? "" : `${d.metadata?.namespace ?? "default"}/`}${d.metadata?.name}`;

export function applyPatches(docs: Obj[], patches: Obj[]): Obj[] {
  const out = [...docs];
  for (const p of patches) {
    const at = out.findIndex((d) => refOf(d) === refOf(p));
    if (at < 0) throw new InputError(`There is no ${refOf(p)} in the cluster file to patch`);
    out[at] = mergePatch(out[at], p);
  }
  return out;
}

/** One kustomization.yaml with a single merged patch per object. */
export function kustomization(docs: Obj[], patches: Obj[]): string {
  const merged = new Map<string, Obj>();
  for (const p of patches) merged.set(refOf(p), mergePatch(merged.get(refOf(p)) ?? {}, p, true));
  return stringify({
    apiVersion: "kustomize.config.k8s.io/v1beta1",
    kind: "Kustomization",
    resources: ["cluster.yaml"],
    patches: [...merged].map(([ref, p]) => {
      const { apiVersion = "v1" } = docs.find((d) => refOf(d) === ref) ?? {};
      return { patch: stringify({ apiVersion, ...p }) };
    }),
  });
}
