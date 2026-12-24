import { strFromU8, strToU8, unzipSync, zipSync } from "fflate";

export type Files = Record<string, string>;
export type Facts = Record<string, string>;
export type Kind = "table" | "column" | "choice" | "form" | "view" | "role" | "flow" | "process" | "variable" | "connection";

export type Component = {
  key: string;
  kind: Kind;
  name: string;
  table: string;
  /** One line per thing that can differ, for example `privilege|prvWritemsnfp_award` -> `Global`. */
  facts: Facts;
  /** Everything the component says, to find the columns it uses. */
  text: string;
  connector?: string;
  /** An environment variable whose type is Number. */
  isNumber?: boolean;
};
export type Requirement = { solution: string; component: string; neededBy: string };
export type Package = {
  uniqueName: string; label: string; version: string; managed: boolean;
  components: Map<string, Component>;
  labels: Map<string, string>;
  requires: Requirement[];
  unread: { name: string; count: number }[];
};

export const MAX_UNPACKED = 80 * 1024 * 1024;

const KIND_LABEL: Record<Kind, string> = {
  table: "Table", column: "Column", choice: "Choice column", form: "Form", view: "View", role: "Security role", flow: "Cloud flow",
  process: "Process", variable: "Environment variable", connection: "Connection reference",
};
export const kindLabel = (k: Kind) => KIND_LABEL[k];

// Component type numbers from the solutioncomponent table. Left out: the ones this reader compares.
const NOT_COMPARED: Record<string, string> = {
  "9": "Global choice", "10": "Relationship", "31": "Report", "36": "Email template", "59": "Chart", "60": "Form", "61": "Web resource", "62": "Site map",
  "63": "Connection role", "66": "Code component", "70": "Column security profile", "80": "Model-driven app", "90": "Plug-in type",
  "91": "Plug-in assembly", "92": "Plug-in step", "150": "Routing rule set", "152": "SLA", "300": "Canvas app",
};
const COMPARED = new Set(["1", "2", "20", "24", "26", "29", "60", "380", "381"]);

const clean = (id: string) => id.trim().replace(/[{}]/g, "").toLowerCase();

export function readZip(bytes: Uint8Array): Files {
  let total = 0, tooBig = false, raw: Record<string, Uint8Array>;
  try {
    raw = unzipSync(bytes, {
      filter: (f) => {
        if (!/\.(xml|json|xaml)$/i.test(f.name)) return false;
        total += f.originalSize;
        if (total > MAX_UNPACKED) tooBig = true;
        return !tooBig;
      },
    });
  } catch {
    throw new Error("This is not a zip file. Export the solution from Power Apps or with pac solution export and open that .zip.");
  }
  if (tooBig) throw new Error("The unpacked solution is larger than 80 MB, more than this page opens.");
  return Object.fromEntries(Object.entries(raw).map(([name, b]) => [name.replace(/\\/g, "/"), strFromU8(b)]));
}

export const packZip = (files: Files): Uint8Array => zipSync(Object.fromEntries(Object.entries(files).map(([k, v]) => [k, strToU8(v)])));

/** Chrome wraps the parser's sentence in text for a page of its own. */
export function xmlFault(said: string): string {
  const line = said.replace(/\s+/g, " ").match(/error on line (\d+) at column (\d+): (.*?)(?: Below is a rendering|$)/);
  return line ? ` Line ${line[1]}, column ${line[2]}: ${line[3].trim().slice(0, 160).replace(/\.$/, "")}.` : "";
}

function parse(text: string, file: string): Document {
  const doc = new DOMParser().parseFromString(text.replace(/^\uFEFF/, ""), "text/xml");
  const bad = doc.getElementsByTagName("parsererror")[0];
  if (bad) throw new Error(`${file} is not well-formed XML.${xmlFault(bad.textContent ?? "")}`);
  return doc;
}

// Walks children by name; exports differ in letter case between versions.
const kids = (el: Element | undefined, name: string) => (el ? [...el.children].filter((c) => c.tagName.toLowerCase() === name.toLowerCase()) : []);
const kid = (el: Element | undefined, ...path: string[]): Element | undefined => path.reduce<Element | undefined>((e, n) => kids(e, n)[0], el);
const deep = (el: Element | undefined, name: string) => (el ? [...el.getElementsByTagName(name)] : []);
const text = (el?: Element) => (el?.textContent ?? "").trim();
const says = (el: Element | undefined, group: string, item: string) => {
  const all = kids(kid(el, group), item);
  return (all.find((l) => l.getAttribute("languagecode") === "1033") ?? all[0])?.getAttribute("description")?.trim() ?? "";
};
const removed = (el: Element) => el.getAttribute("solutionaction") === "Removed";
const xml = (el: Element) => new XMLSerializer().serializeToString(el);

const COLUMN_PROPERTIES = ["Type", "RequiredLevel", "MaxLength", "MinValue", "MaxValue", "Accuracy", "Format", "IsSecured", "IsAuditEnabled", "OptionSetName"];

function formFacts(form: Element, labels: Map<string, string>): Facts {
  const facts: Facts = {};
  let n = 0;
  for (const section of deep(kid(form, "form"), "section")) {
    if (removed(section) || section.closest('[solutionaction="Removed"]')) continue;
    const name = (section.getAttribute("name") || clean(section.getAttribute("id") ?? "") || `section ${++n}`).replace(/\|/g, " ");
    facts[`${name}|section|`] = says(section, "labels", "label") || name;
    for (const cell of deep(section, "cell")) {
      const control = kid(cell, "control");
      if (!control || cell.closest('[solutionaction="Removed"]')) continue;
      const field = (control.getAttribute("datafieldname") || control.getAttribute("id") || "").toLowerCase();
      if (!field) continue;
      const label = says(cell, "labels", "label") || labels.get(field) || field;
      facts[`${name}|field|${field}`] = label + (cell.getAttribute("visible") === "false" ? " (hidden)" : "") + (control.getAttribute("disabled") === "true" ? " (read-only)" : "");
    }
  }
  return facts;
}

const condition = (c: Element) => {
  const values = c.hasAttribute("value") ? [c.getAttribute("value")!] : kids(c, "value").map(text);
  const column = [c.getAttribute("entityname"), c.getAttribute("attribute")].filter(Boolean).join(".");
  return [column, c.getAttribute("operator"), values.join(", ")].filter(Boolean).join(" ");
};
const filterText = (f: Element): string => {
  const parts = [...f.children].map((c) => (c.tagName === "filter" ? `(${filterText(c)})` : condition(c)));
  return parts.join(f.getAttribute("type") === "or" ? " or " : " and ");
};

function viewFacts(view: Element): Facts {
  const facts: Facts = {};
  for (const cell of deep(kid(view, "layoutxml"), "cell")) facts[`column|${cell.getAttribute("name")}`] = "shown";
  const root = kid(view, "fetchxml", "fetch", "entity");
  const scan = (el: Element | undefined, prefix: string) => {
    for (const f of kids(el, "filter")) {
      const one = f.getAttribute("type") === "or" ? [filterText(f)] : [...f.children].map((c) => (c.tagName === "filter" ? filterText(c) : condition(c)));
      for (const line of one) if (line) facts[`filter|${prefix}${line}`] = "applies";
    }
    for (const o of kids(el, "order")) facts[`sort|${prefix}${o.getAttribute("attribute")}`] = o.getAttribute("descending") === "true" ? "newest or largest first" : "oldest or smallest first";
    for (const l of kids(el, "link-entity")) scan(l, `${prefix}${l.getAttribute("alias") || l.getAttribute("name")}.`);
  };
  scan(root, "");
  return facts;
}

const NOISE = new Set(["metadata", "operationMetadataId", "$authentication"]);
function leaves(value: unknown, path: string, out: Facts): void {
  if (value !== null && typeof value === "object") {
    const entries = Object.entries(value).filter(([k]) => !NOISE.has(k));
    if (!entries.length) return;
    for (const [k, v] of entries) leaves(v, path ? `${path}/${k.replace(/\|/g, " ")}` : k, out);
  } else out[path] = String(value);
}

function flowFacts(json: string, name: string): Facts {
  let data;
  try {
    data = JSON.parse(json.replace(/^\uFEFF/, ""));
  } catch {
    throw new Error(`The definition of the cloud flow "${name}" is not valid JSON.`);
  }
  const definition = data?.properties?.definition ?? {};
  const facts: Facts = {};
  leaves({ triggers: definition.triggers ?? {}, actions: definition.actions ?? {} }, "", facts);
  return Object.fromEntries(Object.entries(facts).map(([k, v]) => [`step|${k}`, v]));
}

export function readPackage(input: Files): Package {
  const solutionPath = Object.keys(input).filter((n) => /(^|\/)solution\.xml$/i.test(n)).sort((a, b) => a.length - b.length)[0];
  if (!solutionPath) throw new Error("There is no solution.xml in this zip, so it is not a Dataverse solution.");
  const root = solutionPath.slice(0, -"solution.xml".length);
  const files = new Map(Object.entries(input).filter(([n]) => n.startsWith(root)).map(([n, v]) => [n.slice(root.length).toLowerCase(), v]));

  const manifest = kid(parse(files.get("solution.xml")!, "solution.xml").documentElement, "SolutionManifest");
  const uniqueName = text(kid(manifest, "UniqueName")), version = text(kid(manifest, "Version"));
  if (!uniqueName || !/^\d+(\.\d+){1,3}$/.test(version)) throw new Error("solution.xml has no unique name or no version number.");
  const custom = files.get("customizations.xml");
  if (custom === undefined) throw new Error("There is no customizations.xml next to solution.xml.");
  const body = parse(custom, "customizations.xml").documentElement;
  if (body.tagName !== "ImportExportXml") throw new Error("customizations.xml does not start with ImportExportXml.");

  const components = new Map<string, Component>(), labels = new Map<string, string>();
  const add = (c: Component) => components.set(c.key, c);

  for (const entity of kids(kid(body, "Entities"), "Entity")) {
    const table = text(kid(entity, "Name")).toLowerCase(), tableLabel = kid(entity, "Name")?.getAttribute("LocalizedName") || table;
    const info = kid(entity, "EntityInfo", "entity");
    labels.set(table, tableLabel);
    // A solution that only extends a table carries no properties for the table itself, so its absence later deletes nothing.
    if (info && kid(info, "OwnershipTypeMask")) add({ key: `table:${table}`, kind: "table", name: tableLabel, table, facts: { "table|": tableLabel }, text: table });
    for (const a of kids(kid(info, "attributes"), "attribute")) {
      const name = (text(kid(a, "LogicalName")) || text(kid(a, "Name")) || a.getAttribute("PhysicalName") || "").toLowerCase();
      if (!name) continue;
      const label = says(a, "displaynames", "displayname") || name;
      labels.set(name, label);
      const facts: Facts = { "property|Display name": label };
      for (const p of COLUMN_PROPERTIES) if (kid(a, p)) facts[`property|${p}`] = text(kid(a, p));
      add({ key: `column:${table}.${name}`, kind: "column", name: label, table, facts, text: name });
      const set = kid(a, "optionset");
      if (set) {
        const options = kids(kid(set, "options"), "option").filter((o) => !removed(o));
        add({ key: `choice:${table}.${name}`, kind: "choice", name: label, table, text: name,
          facts: Object.fromEntries(options.map((o) => [`option|${o.getAttribute("value")}`, says(o, "labels", "label")])) });
      }
    }
  }
  for (const entity of kids(kid(body, "Entities"), "Entity")) {
    const table = text(kid(entity, "Name")).toLowerCase();
    for (const forms of kids(kid(entity, "FormXml"), "forms"))
      for (const f of kids(forms, "systemform")) {
        const id = clean(text(kid(f, "formid")));
        add({ key: `form:${id}`, kind: "form", name: says(f, "LocalizedNames", "LocalizedName") || id, table, facts: formFacts(f, labels), text: xml(f) });
      }
    for (const v of kids(kid(entity, "SavedQueries", "savedqueries"), "savedquery")) {
      const id = clean(text(kid(v, "savedqueryid")));
      add({ key: `view:${id}`, kind: "view", name: says(v, "LocalizedNames", "LocalizedName") || id, table, facts: viewFacts(v), text: xml(v) });
    }
  }
  for (const r of kids(kid(body, "Roles"), "Role")) {
    const id = clean(r.getAttribute("id") ?? "");
    add({ key: `role:${id}`, kind: "role", name: r.getAttribute("name") || id, table: "", text: "",
      facts: Object.fromEntries(kids(kid(r, "RolePrivileges"), "RolePrivilege").map((p) => [`privilege|${p.getAttribute("name")}`, p.getAttribute("level") ?? ""])) });
  }
  for (const w of kids(kid(body, "Workflows"), "Workflow")) {
    const id = clean(w.getAttribute("WorkflowId") ?? ""), name = w.getAttribute("Name") || id;
    const path = text(kid(w, "JsonFileName")) || text(kid(w, "XamlFileName"));
    const content = files.get(path.replace(/^\//, "").toLowerCase());
    if (path && content === undefined) throw new Error(`The file of "${name}" (${path}) is missing from the zip.`);
    const cloud = text(kid(w, "Category")) === "5";
    add({ key: `flow:${id}`, kind: cloud ? "flow" : "process", name, table: text(kid(w, "PrimaryEntity")).toLowerCase(), text: content ?? "",
      facts: cloud ? flowFacts(content ?? "{}", name) : { "definition|": (content ?? "").replace(/\s+/g, " ").trim() } });
  }
  for (const [path, content] of files) {
    const m = path.match(/^environmentvariabledefinitions\/[^/]+\/environmentvariabledefinition\.xml$/);
    if (!m) continue;
    const def = parse(content, path).documentElement, name = def.getAttribute("schemaname") ?? "";
    const label = kid(def, "displayname")?.getAttribute("default") || name;
    labels.set(name.toLowerCase(), label);
    add({ key: `variable:${name}`, kind: "variable", name: label, table: "", text: name, facts: { "default|": text(kid(def, "defaultvalue")) }, isNumber: text(kid(def, "type")) === "100000001" });
  }
  for (const c of kids(kid(body, "connectionreferences"), "connectionreference")) {
    const name = c.getAttribute("connectionreferencelogicalname") ?? "";
    add({ key: `connection:${name}`, kind: "connection", name: text(kid(c, "connectionreferencedisplayname")) || name, table: "", text: name,
      facts: { "connector|": text(kid(c, "connectorid")) }, connector: text(kid(c, "connectorid")) });
  }

  const unread = new Map<string, number>();
  for (const r of kids(kid(manifest, "RootComponents"), "RootComponent")) {
    const type = r.getAttribute("type") ?? "";
    if (!COMPARED.has(type)) unread.set(NOT_COMPARED[type] ?? `Component type ${type}`, (unread.get(NOT_COMPARED[type] ?? `Component type ${type}`) ?? 0) + 1);
  }
  const requires = kids(kid(manifest, "MissingDependencies"), "MissingDependency").map((d) => {
    const need = kid(d, "Required"), by = kid(d, "Dependent");
    const called = (e?: Element) => e?.getAttribute("displayName") || e?.getAttribute("schemaName") || "a component";
    return { solution: need?.getAttribute("solution") ?? "", component: called(need), neededBy: called(by) };
  });
  return { uniqueName, label: says(manifest, "LocalizedNames", "LocalizedName") || uniqueName, version, managed: text(kid(manifest, "Managed")) === "1",
    components, labels, requires, unread: [...unread].map(([name, count]) => ({ name, count })) };
}
