import { Change, Input, Mapping, ModuleSpec } from "./types";

const m = (resource: string, attr: string, expr: string): Mapping => ({ resource, attr, expr });

export const KNOWN: Record<string, Input> = {
  store_name: { type: "string", required: true, aws: m("aws_s3_bucket", "bucket", "var.store_name"), azure: m("azurerm_storage_account", "name", "var.store_name") },
  public_access: {
    type: "bool", default: false,
    aws: m("aws_s3_bucket_public_access_block", "block_public_acls", "!var.public_access"),
    azure: m("azurerm_storage_account", "allow_nested_items_to_be_public", "var.public_access"),
  },
  encryption: {
    type: "bool", default: true,
    aws: m("aws_s3_bucket_server_side_encryption_configuration", "sse_algorithm", 'var.encryption ? "aws:kms" : "AES256"'),
    azure: m("azurerm_storage_account", "infrastructure_encryption_enabled", "var.encryption"),
  },
  tags: { type: "map", default: {}, aws: m("aws_s3_bucket", "tags", "var.tags"), azure: m("azurerm_storage_account", "tags", "var.tags") },
  versioning: {
    type: "bool", default: true,
    aws: m("aws_s3_bucket_versioning", "status", 'var.versioning ? "Enabled" : "Suspended"'),
    azure: m("azurerm_storage_account", "versioning_enabled", "var.versioning"),
  },
  retention_days: {
    type: "number", default: 30,
    aws: m("aws_s3_bucket_lifecycle_configuration", "expiration_days", "var.retention_days"),
    azure: m("azurerm_storage_management_policy", "delete_after_days", "var.retention_days"),
  },
  kms_key_id: {
    type: "string", default: null,
    aws: m("aws_s3_bucket_server_side_encryption_configuration", "kms_master_key_id", "var.kms_key_id"),
    azure: m("azurerm_storage_account", "customer_managed_key_id", "var.kms_key_id"),
  },
};

const pick = (...names: string[]): Record<string, Input> => Object.fromEntries(names.map((n) => [n, structuredClone(KNOWN[n])]));

export const BASE: ModuleSpec = {
  name: "private-store",
  version: "1.2.0",
  inputs: pick("store_name", "public_access", "encryption", "tags", "versioning"),
};

const spec = (mutate: (s: ModuleSpec) => void): ModuleSpec => {
  const s = structuredClone(BASE);
  mutate(s);
  return s;
};

export const CHANGES: Change[] = [
  {
    id: "c1", title: "Add a retention window", author: "person", declaredBump: "minor",
    summary: "New optional input retention_days (default 30) on both clouds.",
    spec: spec((s) => { s.inputs.retention_days = structuredClone(KNOWN.retention_days); }),
  },
  {
    id: "c2", title: "Rename store_name to name", author: "agent", declaredBump: "minor",
    summary: "Agent tidy-up: store_name becomes a required input called name.",
    spec: spec((s) => {
      const { aws, azure } = s.inputs.store_name;
      delete s.inputs.store_name;
      s.inputs.name = { type: "string", required: true, aws: { ...aws!, expr: "var.name" }, azure: { ...azure!, expr: "var.name" } };
    }),
  },
  {
    id: "c3", title: "Default public_access to true for testing", author: "agent", declaredBump: "patch",
    summary: "Agent makes test stores easier to reach by flipping the default.",
    spec: spec((s) => { s.inputs.public_access.default = true; }),
  },
  {
    id: "c4", title: "Customer-managed key input", author: "agent", declaredBump: "minor",
    summary: "Adds a required kms_key_id, wired for AWS only.",
    spec: spec((s) => {
      s.inputs.kms_key_id = { ...structuredClone(KNOWN.kms_key_id), required: true, default: undefined };
      delete s.inputs.kms_key_id.azure;
    }),
  },
  {
    id: "c5", title: "Drop the tags input", author: "person", declaredBump: "minor",
    summary: "Simplify the interface by removing tags.",
    spec: spec((s) => { delete s.inputs.tags; }),
  },
  {
    id: "c6", title: "Retire the versioning toggle", author: "person", declaredBump: "major",
    summary: "Versioning is always on from now; the input goes away. Declared as a major release.",
    spec: spec((s) => { delete s.inputs.versioning; }),
  },
];

export const byId = (id: string): Change | undefined => CHANGES.find((c) => c.id === id);
