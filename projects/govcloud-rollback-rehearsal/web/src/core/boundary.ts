import { parseDocument } from "yaml";
import { containers, parseImage, place, podOf, syncSteps, type Image, type Leaf, type Obj, type Step } from "./manifests.ts";
import { InputError, type Edit, type Finding } from "./types.ts";

export interface Destination {
  name: string;
  partition?: string;
  regions: string[] | null;
  registry?: string;
  accounts: Record<string, string>;
  requireSignature: boolean;
  images: { repository: string; tag?: string; digest?: string; signed: boolean }[] | null;
  secrets: string[] | null;
  configMaps: string[] | null;
  models: { id: string; approved: boolean }[] | null;
  outbound: string[] | null;
  migrationsAppliedIn: string[];
}

export function parseDestination(text: string): Destination {
  // failsafe keeps every value as written: tag 4.10 stays "4.10", an account keeps its leading zero
  const doc = parseDocument(text, { schema: "failsafe" });
  if (doc.errors[0]) throw new InputError("destination", `This is not valid YAML: ${doc.errors[0].message.split("\n")[0]}`, doc.errors[0].linePos?.[0].line);
  const d = doc.toJS();
  if (!d || typeof d !== "object" || Array.isArray(d)) throw new InputError("destination", "The destination file needs keys such as partition, regions, registry and images.");
  const strings = (key: string): string[] | null => {
    if (d[key] === undefined) return null;
    if (!Array.isArray(d[key])) {
      if (d[key] === "") return [];
      throw new InputError("destination", `${key} must be a list.`);
    }
    return d[key].map(String);
  };
  const maps = (key: string, need: string): any[] | null => {
    if (d[key] === undefined) return null;
    if (d[key] === "") return [];
    if (!Array.isArray(d[key]) || d[key].some((x: any) => typeof x !== "object" || !x?.[need]))
      throw new InputError("destination", `Each entry of ${key} needs the key ${need}.`);
    return d[key];
  };
  return {
    name: d.name || "the destination",
    partition: d.partition || undefined,
    regions: strings("regions"),
    registry: d.registry || undefined,
    accounts: d.accounts && typeof d.accounts === "object" ? d.accounts : {},
    requireSignature: d.requireSignature === "true",
    images: maps("images", "repository")?.map((i) => ({ ...i, signed: i.signed === "true" })) ?? null,
    secrets: strings("secrets"),
    configMaps: strings("configMaps"),
    models: maps("models", "id")?.map((m) => ({ id: m.id, approved: m.approved === "true" })) ?? null,
    outbound: strings("outbound"),
    migrationsAppliedIn: strings("migrationsAppliedIn") ?? [],
  };
}

const held = (i: Image, d: Destination) =>
  d.images?.find((x) => x.repository === i.repository && (i.digest ? x.digest === i.digest : x.tag === i.tag));
const shown = (i: Image) => `${i.repository}${i.digest ? `@${i.digest.slice(0, 19)}` : `:${i.tag}`}`;

/** Why the destination cannot start this image, or null. */
export function imageProblem(ref: string, d: Destination): "registry" | "missing" | "unsigned" | null {
  const i = parseImage(ref);
  if (d.registry && i.registry !== d.registry) return "registry";
  if (d.images && !held(i, d)) return "missing";
  if (d.images && d.requireSignature && !held(i, d)!.signed) return "unsigned";
  return null;
}

export const stepLabel = (s: Pick<Step, "phase" | "wave">) =>
  s.phase === "Sync" ? `Wave ${s.wave}` : s.wave ? `${s.phase} ${s.wave}` : s.phase;

const keyOf = (o: Obj, leaf: Leaf): string => {
  const last = leaf.path.at(-1);
  if (last !== "value") return String(last);
  const parent = leaf.path.slice(0, -1).join("\0");
  return o.leaves.find((l) => l.path.at(-1) === "name" && l.path.slice(0, -1).join("\0") === parent)?.value ?? "value";
};

const REGION = /^[a-z]{2}(-[a-z]+)+-\d$/;
// A URL with or without a login, or a bare AWS host as SMTP_HOST or DB_HOST hold it.
const HOST = /https?:\/\/(?:[^\s/@]*@)?([^\s/:"'@]+)|([\w-]+(?:\.[\w-]+)*\.amazonaws\.com)\b/g;
const AWS_REGION = /\.([a-z]{2}(?:-[a-z]+)+-\d)\.(?:[\w-]+\.)*amazonaws\.com$/;
const inCluster = (h: string) => !h.includes(".") || /(\.svc|\.local|\.internal)$/.test(h) || /^(127|10)\./.test(h);

export function unchecked(d: Destination): string[] {
  const out: string[] = [];
  if (!d.partition) out.push("ARNs (no partition given)");
  if (!d.regions) out.push("AWS regions (no regions given)");
  if (!d.registry) out.push("where images come from (no registry given)");
  if (!d.images) out.push("whether images exist (no images given)");
  else if (!d.requireSignature) out.push("image signatures (requireSignature is not true)");
  if (!d.secrets) out.push("Secrets (no secrets given)");
  if (!d.configMaps) out.push("ConfigMaps (no configMaps given)");
  if (!d.models) out.push("AI models (no models given)");
  if (!d.outbound) out.push("outbound hosts (no outbound list given)");
  return out;
}

export function checkBoundary(objects: Obj[], runningObjects: Obj[], d: Destination): Finding[] {
  const steps = syncSteps(objects);
  const out: Finding[] = [];
  const stepOf = (o: Obj) => steps.findIndex((s) => s.objects.includes(o));

  for (const o of objects) {
    if (!place(o)) continue;
    const step = stepOf(o);
    const where = { step, object: `${o.kind} ${o.name}`, template: o.template };
    const edit = (l: Leaf, from: string, to: string): Edit => ({ doc: o.doc, path: l.path, from, to });
    const pod = podOf(o);
    // Argo CD waits for Jobs and for the pods of a Deployment, not for those a CronJob starts later.
    const waits = o.kind !== "CronJob";
    const kind = waits ? ("stop" as const) : ("leaves" as const);
    const stuck = waits ? "The pods stay in ImagePullBackOff and the sync waits for them until it fails." : "The sync does not wait for a CronJob, so it goes on. Each scheduled run then stays in ImagePullBackOff.";

    for (const ref of new Set(pod ? containers(pod).map((c) => String(c.image ?? "")).filter(Boolean) : [])) {
      const leaf = o.leaves.find((l) => l.path.at(-1) === "image" && l.value === ref);
      const line = leaf?.line ?? o.line;
      const i = parseImage(ref);
      const problem = imageProblem(ref, d);
      if (problem === "registry") {
        const copy = held(i, d);
        out.push({
          ...where, line, kind, noPods: true, found: ref, controls: ["SC-7"],
          title: `${shown(i)} comes from a registry outside the boundary`,
          why: `The nodes can only pull from ${d.registry}. ${stuck}`,
          ...(copy && leaf
            ? { fix: { label: "Pull the copy inside the boundary", edits: [edit(leaf, i.registry, d.registry!)] } }
            : { todo: `No copy exists in the destination. Copy and sign it first: crane copy ${ref} ${d.registry}/${i.repository}${i.tag ? `:${i.tag}` : ""}` }),
        });
      } else if (problem === "missing")
        out.push({
          ...where, line, kind, noPods: true, found: ref, controls: ["CM-8"],
          title: `${shown(i)} is not in the destination registry`,
          why: stuck,
          todo: "Copy the image in and sign it, then add it to the destination file.",
        });
      else if (problem === "unsigned")
        out.push({
          ...where, line, kind, noPods: true, found: ref, controls: ["CM-14"],
          title: `${shown(i)} is not signed`,
          why: "The admission policy of the destination refuses pods with an unsigned image.",
          todo: "Sign the image, then set signed: true in the destination file.",
        });
    }

    if (pod) {
      const wanted: { kind: "Secret" | "ConfigMap"; name: string }[] = [];
      const want = (kind: "Secret" | "ConfigMap", r: any, key = "name") => {
        if (r?.[key] && r.optional !== true) wanted.push({ kind, name: String(r[key]) });
      };
      for (const c of containers(pod)) {
        for (const e of c.envFrom ?? []) (want("Secret", e.secretRef), want("ConfigMap", e.configMapRef));
        for (const e of c.env ?? []) (want("Secret", e.valueFrom?.secretKeyRef), want("ConfigMap", e.valueFrom?.configMapKeyRef));
      }
      for (const v of pod.volumes ?? []) (want("Secret", v.secret, "secretName"), want("ConfigMap", v.configMap));
      const makes = (x: Obj, w: { kind: string; name: string }) =>
        (x.kind === w.kind && x.name === w.name) ||
        (w.kind === "Secret" && ((x.kind === "ExternalSecret" && (x.spec.target?.name ?? x.name) === w.name) || (x.kind === "SealedSecret" && x.name === w.name)));
      const seen = new Set<string>();
      for (const w of wanted) {
        const held = w.kind === "Secret" ? d.secrets : d.configMaps;
        if (!held || held.includes(w.name) || seen.has(w.kind + w.name) || runningObjects.some((x) => place(x) && makes(x, w))) continue;
        seen.add(w.kind + w.name);
        const maker = objects.filter((x) => place(x) && makes(x, w)).map(stepOf).sort((a, b) => a - b)[0];
        if (maker !== undefined && maker <= step) continue;
        const leaf = o.leaves.find((l) => l.value === w.name && ["name", "secretName"].includes(String(l.path.at(-1))) && l.path.length > 2);
        out.push({
          ...where, line: leaf?.line ?? o.line, kind, noPods: true, found: w.name, controls: ["CM-6"],
          title: `${w.kind} ${w.name} does not exist yet`,
          why: maker === undefined
            ? "Nothing creates it, here or in the destination. The container cannot be created."
            : `${stepLabel(steps[maker])} creates it, and that runs after ${stepLabel(steps[step])}. The container cannot be created.`,
          todo: maker === undefined ? "Create it in the destination, then add it to the destination file." : "Give the object that creates it an earlier wave or hook.",
        });
      }
    }

    for (const l of o.leaves) {
      const at = { ...where, line: l.line };
      if (l.path.at(-1) === "image") continue;
      const arn = d.partition && [...l.value.matchAll(/arn:(aws[\w-]*):([^:\s]*):([^:\s]*):([^:\s]*)/g)].find((m) => m[1] !== d.partition);
      if (arn) {
        const [whole, partition, service, region, account] = arn;
        const target = d.accounts[account];
        const to = `arn:${d.partition}:${service}:${region && d.regions ? d.regions[0] : region}:${target ?? account}`;
        out.push({
          ...at, kind: "leaves", found: l.value, controls: ["CM-6"],
          title: `This ARN belongs to partition ${partition}, not ${d.partition}`,
          why: "Partitions share no accounts or roles. The pod starts, and each AWS call it makes with this ARN is refused.",
          ...(target || !account
            ? { fix: { label: "Use the same name in the destination account", edits: [edit(l, whole, to)] } }
            : { todo: `The destination file does not say which account replaces ${account}.` }),
        });
        continue;
      }
      const inBody = ["spec", "data", "stringData"].some((k) => l.path.includes(k));
      if (!inBody) continue;
      const key = keyOf(o, l);
      if (d.regions && REGION.test(l.value) && /region$/i.test(key) && !d.regions.includes(l.value)) {
        out.push({
          ...at, kind: "leaves", found: `${key}: ${l.value}`, controls: ["SC-7", "SA-9(5)"],
          title: `${key} points to ${l.value}`,
          why: `Calls would go to a region outside the boundary. Allowed here: ${d.regions.join(", ")}.`,
          fix: d.regions[0] ? { label: `Use ${d.regions[0]}`, edits: [edit(l, l.value, d.regions[0])] } : undefined,
        });
        continue;
      }
      if (d.models && /(^|_)model(_?id|_?name)?$/i.test(key)) {
        const known = d.models.find((m) => m.id === l.value);
        if (!known?.approved) {
          const approved = d.models.filter((m) => m.approved);
          out.push({
            ...at, kind: "leaves", found: `${key}: ${l.value}`, controls: ["SA-9", "CM-7"],
            title: `Model ${l.value} is ${known ? "not approved" : "not offered"} in the destination`,
            why: known ? "The region offers it, but Security/GRC has not approved it for this data." : "The pod starts and each call to the model fails.",
            ...(approved.length === 1
              ? { fix: { label: `Use ${approved[0].id}, the approved one`, edits: [edit(l, l.value, approved[0].id)] } }
              : { todo: approved.length ? `Choose one of: ${approved.map((m) => m.id).join(", ")}.` : "No model is approved there yet. Turn the feature off for this release." }),
          });
        }
        continue;
      }
      for (const [, inUrl, bare] of l.value.matchAll(HOST)) {
        const host = inUrl ?? bare;
        const region = AWS_REGION.exec(host)?.[1];
        if (region && d.regions && !d.regions.includes(region))
          out.push({
            ...at, kind: "leaves", found: `${key}: ${l.value}`, controls: ["SC-7", "SA-9(5)"],
            title: `${host} is an endpoint outside the boundary`,
            why: `Data sent there leaves the authorised regions: ${d.regions.join(", ")}.`,
            fix: d.regions[0] ? { label: `Use the ${d.regions[0]} endpoint`, edits: [edit(l, region, d.regions[0])] } : undefined,
          });
        else if (!region && d.outbound && !inCluster(host) && !d.outbound.includes(host))
          out.push({
            ...at, kind: "leaves", found: `${key}: ${l.value}`, controls: ["SC-7", "SA-9"],
            title: `${host} is not on the outbound list`,
            why: "The firewall drops the call. Opening it is a decision for Security/GRC, because data would leave the boundary.",
            todo: "Ask for approval and add the host to the destination file, or turn the feature off for this release.",
          });
      }
    }
  }
  return out;
}
