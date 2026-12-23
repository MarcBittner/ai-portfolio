import { contentModel, type ContentTypeId, type PlacedEntry, type Surface } from "./content";

export const CURRENT_VERSION = "2.4.0";

export type ChangeId = "rename-price" | "require-image-alt" | "remove-promo" | "add-footnote" | "fix-contrast";

export type Change = {
  id: ChangeId;
  label: string;
  component: string;
  type: ContentTypeId;
  level: "major" | "minor" | "patch";
  adapter?: string;
};

export const changes: Change[] = [
  {
    id: "rename-price",
    label: "Rename the PlanCard prop price to monthlyPrice",
    component: "PlanCard",
    type: "planCard",
    level: "major",
    adapter: "Keep reading the old price field and pass it to monthlyPrice",
  },
  {
    id: "require-image-alt",
    label: "Make the Hero prop imageAlt required",
    component: "Hero",
    type: "hero",
    level: "major",
    adapter: "Use the heading when an entry has no imageAlt",
  },
  {
    id: "remove-promo",
    label: "Remove the Notice tone promo",
    component: "Notice",
    type: "notice",
    level: "major",
    adapter: "Show promo entries with the info tone",
  },
  { id: "add-footnote", label: "Add an optional PlanCard prop footnote", component: "PlanCard", type: "planCard", level: "minor" },
  { id: "fix-contrast", label: "Fix low contrast on the Notice warning tone", component: "Notice", type: "notice", level: "patch" },
];

export type Release = { changes: ChangeId[]; adapters: ChangeId[] };

export type Problem = { entryId: string; title: string; surfaces: Surface[]; reason: string; changeId?: ChangeId };

export type Mapped = { component: string; props: Record<string, string>; errors: { reason: string; changeId?: ChangeId }[] };

// Turns one entry into the props the chosen release of the component would receive.
export function mapEntry(entry: PlacedEntry, release: Release): Mapped {
  const type = entry.sys.contentType.sys.id;
  const model = contentModel[type];
  const on = (id: ChangeId) => release.changes.includes(id);
  const adapted = (id: ChangeId) => release.adapters.includes(id);
  const props: Record<string, string> = {};
  const errors: Mapped["errors"] = [];

  for (const field of model.fields) {
    const value = entry.fields[field.id]?.trim();
    if (!value) {
      if (field.required) errors.push({ reason: `Required field ${field.id} is empty` });
      continue;
    }
    if (field.options && !field.options.includes(value)) {
      errors.push({ reason: `${value} is not an allowed ${field.id}` });
      continue;
    }
    props[field.id] = value;
  }

  if (type === "planCard" && on("rename-price")) {
    if (adapted("rename-price") && props.price) props.monthlyPrice = props.price;
    else errors.push({ reason: "monthlyPrice is missing: the entry still fills price", changeId: "rename-price" });
    delete props.price;
  }
  if (type === "hero" && on("require-image-alt") && !props.imageAlt) {
    if (adapted("require-image-alt") && props.heading) props.imageAlt = props.heading;
    else errors.push({ reason: "imageAlt is now required and this entry has none", changeId: "require-image-alt" });
  }
  if (type === "notice" && on("remove-promo") && props.tone === "promo") {
    if (adapted("remove-promo")) props.tone = "info";
    else {
      delete props.tone;
      errors.push({ reason: "Tone promo no longer exists in Notice", changeId: "remove-promo" });
    }
  }
  if (type === "planCard" && on("add-footnote")) props.footnote = "";

  return { component: model.component, props, errors };
}

export function nextVersion(release: Release): { level: "major" | "minor" | "patch" | "none"; version: string } {
  const picked = changes.filter((c) => release.changes.includes(c.id));
  // An adapter keeps old content working, so that change ships as a minor with a deprecation.
  const levels = picked.map((c) => (c.adapter && release.adapters.includes(c.id) ? "minor" : c.level));
  const level = (["major", "minor", "patch"] as const).find((l) => levels.includes(l)) ?? "none";
  const [major, minor, patch] = CURRENT_VERSION.split(".").map(Number);
  const version = {
    major: `${major + 1}.0.0`,
    minor: `${major}.${minor + 1}.0`,
    patch: `${major}.${minor}.${patch + 1}`,
    none: CURRENT_VERSION,
  }[level];
  return { level, version };
}

export function releaseNotes(release: Release): string[] {
  return changes
    .filter((c) => release.changes.includes(c.id))
    .map((c) => {
      if (c.adapter && release.adapters.includes(c.id)) return `Deprecated: ${c.label}. ${c.adapter}.`;
      const head = c.level === "major" ? "Breaking" : c.level === "minor" ? "Added" : "Fixed";
      return `${head}: ${c.label}.`;
    });
}

export function checkRelease(entries: PlacedEntry[], release: Release) {
  const problems: Problem[] = entries.flatMap((e) =>
    mapEntry(e, release).errors.map((err) => ({ entryId: e.sys.id, title: e.title, surfaces: e.surfaces, ...err })),
  );
  const surfaces = [...new Set(problems.flatMap((p) => p.surfaces))];
  return {
    ...nextVersion(release),
    canShip: problems.length === 0,
    broken: new Set(problems.map((p) => p.entryId)).size,
    surfaces,
    problems,
    notes: releaseNotes(release),
  };
}

export function parseRelease(body: unknown): Release | null {
  const known = new Set(changes.map((c) => c.id as string));
  const list = (v: unknown): v is ChangeId[] => Array.isArray(v) && v.every((x) => typeof x === "string" && known.has(x));
  const b = body as Partial<Release> | null;
  return b && list(b.changes) && list(b.adapters) ? { changes: b.changes, adapters: b.adapters } : null;
}
