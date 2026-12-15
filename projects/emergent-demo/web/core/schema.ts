export type NodeType = "Card" | "Stack" | "Heading" | "Text" | "TextField" | "Button" | "Badge" | "DataTable";
export type PropValue = string | number | boolean;
export type Tone = "primary" | "neutral" | "danger" | "warning" | "caution";

export interface UiNode {
  id: string;
  type: NodeType;
  props: Record<string, PropValue>;
  children: UiNode[];
}

export const TOKEN_SET = "tokens v3";

export const TONES: Record<Tone, { bg: string; fg: string }> = {
  primary: { bg: "#1d4ed8", fg: "#ffffff" },
  neutral: { bg: "#e5e7eb", fg: "#111827" },
  danger: { bg: "#b91c1c", fg: "#ffffff" },
  warning: { bg: "#f59e0b", fg: "#ffffff" },
  caution: { bg: "#92400e", fg: "#ffffff" },
};

export const LEGACY_TONES: Record<string, Tone> = { amber: "primary" };

export interface PropDef {
  kind: "string" | "number" | "enum";
  values?: readonly string[];
  max?: number;
}

export interface ComponentDef {
  props: Record<string, PropDef>;
  children: readonly NodeType[];
}

const tone: PropDef = { kind: "enum", values: Object.keys(TONES) };
const text: PropDef = { kind: "string" };

export const REGISTRY: Record<NodeType, ComponentDef> = {
  Card: { props: {}, children: ["Stack", "Heading", "Text", "DataTable"] },
  Stack: {
    props: { gap: { kind: "enum", values: ["sm", "md", "lg"] } },
    children: ["Card", "Stack", "Heading", "Text", "TextField", "Button", "Badge", "DataTable"],
  },
  Heading: { props: { text, level: { kind: "number", max: 4 } }, children: [] },
  Text: { props: { text }, children: [] },
  TextField: {
    props: { label: text, type: { kind: "enum", values: ["text", "email", "password"] }, placeholder: text },
    children: [],
  },
  Button: {
    props: { label: text, ariaLabel: text, icon: { kind: "enum", values: ["none", "trash", "plus"] }, tone },
    children: [],
  },
  Badge: { props: { text, tone }, children: [] },
  DataTable: {
    props: {
      source: { kind: "enum", values: ["products", "contacts"] },
      caption: text,
      rows: { kind: "number", max: 5000 },
      virtualize: { kind: "enum", values: ["off", "on"] },
    },
    children: [],
  },
};

export function emptyPage(): UiNode {
  return { id: "root", type: "Stack", props: { gap: "md" }, children: [] };
}

export function node(id: string, type: NodeType, props: Record<string, PropValue> = {}, children: UiNode[] = []): UiNode {
  return { id, type, props, children };
}
