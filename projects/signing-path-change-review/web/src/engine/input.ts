import yaml from "js-yaml";
import type { Resource } from "./types";

export const MAX_CHARS = 300_000;
const MAX_NODES = 40_000;

export type Obj = Record<string, unknown>;
export const obj = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
export const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : v === undefined || v === null ? [] : [v]);
export const str = (v: unknown): string => (typeof v === "string" || typeof v === "number" ? String(v) : "");

const K8S = new Set([
  "Role", "ClusterRole", "RoleBinding", "ClusterRoleBinding", "ServiceAccount", "Deployment", "StatefulSet",
  "DaemonSet", "Job", "CronJob", "Pod", "Application", "AppProject",
]);
// Kinds that grant no access, so skipping them cannot hide a route.
const NO_ACCESS = new Set(["Namespace", "Service", "NetworkPolicy", "HorizontalPodAutoscaler", "PodDisruptionBudget"]);
const AWS: Record<string, string> = {
  "aws:iam/role:Role": "Role",
  "aws:iam/rolePolicy:RolePolicy": "RolePolicy",
  "aws:iam/policy:Policy": "Policy",
  "aws:iam/rolePolicyAttachment:RolePolicyAttachment": "Attachment",
  "aws:kms/key:Key": "Key",
};
const CUSTOM = new Set(["Team", "Repository", "DetectionRule", "LogCollection", "RequiredAccess"]);

export class InputError extends Error {}

/** Aliases are cheap to write and expensive to walk, and can point at themselves. */
function guardSize(value: unknown) {
  let nodes = 0;
  const walk = (v: unknown, depth: number) => {
    nodes += 1;
    if (nodes > MAX_NODES || depth > 40) throw new InputError("Input is too large or nests too deeply to review.");
    if (v && typeof v === "object") for (const child of Object.values(v)) walk(child, depth + 1);
  };
  walk(value, 0);
}

function documents(text: string): Obj[] {
  if (text.length > MAX_CHARS) throw new InputError("Input is too large to review (300,000 characters at most).");
  let docs: unknown[];
  try {
    docs = yaml.loadAll(text);
  } catch (e) {
    throw new InputError(`Could not read this as YAML or JSON: ${(e as Error).message.split("\n")[0]}`);
  }
  guardSize(docs);
  const out: Obj[] = [];
  for (const doc of docs) {
    if (doc === null || doc === undefined) continue;
    if (typeof doc !== "object") throw new InputError("Could not read this as resources. Expected YAML or JSON objects.");
    for (const d of arr(doc)) {
      const o = obj(d);
      if (o.kind === "List") out.push(...arr(o.items).map(obj));
      else out.push(o);
    }
  }
  return out;
}

function fromPulumi(type: string, name: string, inputs: Obj, deleted: boolean, outputs: Obj = {}): Resource | string | null {
  if (type.startsWith("kubernetes:")) {
    const kind = type.split(":").pop() ?? "";
    return fromDoc({ apiVersion: "v1", ...inputs, kind, metadata: { name, ...obj(inputs.metadata) }, delete: deleted });
  }
  const short = Object.hasOwn(AWS, type) ? AWS[type] : undefined;
  if (!short) return `${type} "${name}": this resource type is not read`;
  const own = str(inputs.name) || name;
  return { id: `aws/${short}/${name}`, kind: short, name: own, ns: "", body: inputs, deleted, arn: str(outputs.arn) || str(inputs.arn) || undefined };
}

function fromDoc(doc: Obj): Resource | string | null {
  const deleted = doc.delete === true;
  if (typeof doc.type === "string") return fromPulumi(doc.type, str(doc.name), obj(doc.inputs), deleted);
  const kind = str(doc.kind);
  const meta = obj(doc.metadata);
  if (CUSTOM.has(kind) && !doc.apiVersion) {
    const name = str(doc.name) || str(doc.id);
    return { id: name ? `${kind}/${name}` : kind, kind, name, ns: "", body: doc, deleted };
  }
  if (K8S.has(kind)) {
    const name = str(meta.name);
    if (!name) return `${kind}: a resource without metadata.name is not read`;
    const cluster = kind.startsWith("Cluster");
    const ns = cluster ? "" : str(meta.namespace) || "default";
    return { id: `k8s/${kind}/${ns}/${name}`, kind, name, ns, body: doc, deleted };
  }
  if (NO_ACCESS.has(kind)) return null;
  return `${kind || "A document without a kind"} ${str(meta.name) || str(doc.name)}: this is not read`.replace("  ", " ");
}

export interface Parsed {
  items: Resource[];
  unread: string[];
}

export function parse(text: string): Parsed {
  const result: Parsed = { items: [], unread: [] };
  const add = (r: Resource | string | null) => {
    if (typeof r === "string") result.unread.push(r);
    else if (r) result.items.push(r);
  };
  for (const doc of documents(text)) {
    const state = obj(doc.deployment);
    if (Array.isArray(doc.steps)) {
      for (const raw of doc.steps) {
        const step = obj(raw);
        const op = str(step.op);
        if (op === "same" || op === "read" || op === "refresh") continue;
        const deleted = op === "delete" || op === "delete-replaced";
        const next = obj(deleted ? step.oldState : step.newState);
        const type = str(next.type);
        if (!type || type.startsWith("pulumi:")) continue;
        add(fromPulumi(type, str(step.urn).split("::").pop() ?? "", obj(next.inputs), deleted, obj(next.outputs)));
      }
    } else if (Array.isArray(state.resources)) {
      for (const raw of state.resources) {
        const r = obj(raw);
        const type = str(r.type);
        if (!type.startsWith("pulumi:")) add(fromPulumi(type, str(r.urn).split("::").pop() ?? "", obj(r.inputs), false, obj(r.outputs)));
      }
    } else add(fromDoc(doc));
  }
  return result;
}

export function apply(base: Resource[], change: Resource[]): Resource[] {
  const map = new Map(base.map((r) => [r.id, r]));
  for (const r of change) {
    if (r.deleted) map.delete(r.id);
    else map.set(r.id, { ...r, arn: r.arn ?? map.get(r.id)?.arn });
  }
  return [...map.values()];
}
