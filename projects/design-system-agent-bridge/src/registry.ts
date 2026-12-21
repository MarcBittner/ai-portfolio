export interface Prop {
  name: string;
  type: "enum" | "boolean" | "string" | "node";
  values?: string[];
  default?: string | boolean;
  description: string;
}
export interface Component {
  name: string;
  status: "stable" | "beta" | "deprecated";
  replacedBy?: string;
  description?: string;
  figma?: string[];
  props: Prop[];
  tokens: string[];
  a11y?: string;
  example?: string;
}

export const TOKENS: Record<string, string> = {
  "color.brand.500": "#009fd9",
  "color.brand.700": "#006f96",
  "color.gray.100": "#f4f5f6",
  "color.gray.600": "#5c6670",
  "color.gray.900": "#1f2328",
  "color.danger.500": "#d6402b",
  "color.white": "#ffffff",
  "space.2": "8px",
  "space.3": "12px",
  "space.4": "16px",
  "radius.md": "6px",
};

export const COMPONENTS: Component[] = [
  {
    name: "Button",
    status: "stable",
    description: "Triggers one action. Use a link for navigation.",
    figma: ["Button", "Btn"],
    props: [
      { name: "theme", type: "enum", values: ["primary", "secondary", "danger"], default: "primary", description: "Visual weight; one primary per view." },
      { name: "size", type: "enum", values: ["small", "medium", "large"], default: "medium", description: "Touch target: large is 48px." },
      { name: "disabled", type: "boolean", default: false, description: "Blocks the action and dims the label." },
    ],
    tokens: ["color.brand.500", "color.brand.700", "color.white", "space.3", "radius.md"],
    a11y: "Native button element; label required; focus ring from color.brand.700.",
    example: '<Button theme="primary" size="large">Book now</Button>',
  },
  {
    name: "TextInput",
    status: "stable",
    description: "Single-line text field with label and error text.",
    figma: ["Input", "TextField"],
    props: [
      { name: "label", type: "string", description: "Visible label; never placeholder-only." },
      { name: "error", type: "string", description: "Error text shown under the field." },
      { name: "disabled", type: "boolean", default: false, description: "Read-only and dimmed." },
    ],
    tokens: ["color.gray.600", "color.danger.500", "space.2", "radius.md"],
    a11y: "Label bound with htmlFor; error announced through aria-describedby.",
    example: '<TextInput label="Zip code" error="Enter 5 digits" />',
  },
  {
    name: "Tag",
    status: "stable",
    description: "Short status or category label.",
    figma: ["Tag", "Badge"],
    props: [{ name: "theme", type: "enum", values: ["gray", "brand", "danger"], default: "gray", description: "Colour family." }],
    tokens: ["color.gray.100", "color.gray.900", "space.2"],
    a11y: "Text only; colour never carries the meaning alone.",
    example: '<Tag theme="brand">Top Pro</Tag>',
  },
  {
    name: "Modal",
    status: "beta",
    description: "Blocking dialog for one decision.",
    figma: ["Modal", "Dialog"],
    props: [
      { name: "title", type: "string", description: "Dialog heading." },
      { name: "onClose", type: "node", description: "Close handler; Esc and backdrop call it." },
    ],
    tokens: ["color.white", "space.4", "radius.md"],
    a11y: "role=dialog, focus trapped, returns focus to the opener.",
  },
  {
    name: "Card",
    status: "stable",
    description: "Grouped content with an optional action.",
    figma: ["Card", "Tile"],
    props: [{ name: "padding", type: "enum", values: ["small", "medium"], default: "medium", description: "Inner space." }],
    tokens: ["color.white", "color.gray.100", "space.4", "radius.md"],
    a11y: "Not interactive by itself; wrap the title in a link when the card navigates.",
    example: "<Card padding=\"medium\">…</Card>",
  },
  {
    name: "Tooltip",
    status: "stable",
    figma: ["Tooltip"],
    props: [{ name: "text", type: "string", description: "Hint text" }],
    tokens: ["color.gray.900", "space.2"],
  },
  {
    name: "PrimaryButton",
    status: "deprecated",
    replacedBy: "Button",
    description: "Old name for Button theme=primary.",
    figma: ["PrimaryButton"],
    props: [{ name: "big", type: "boolean", default: false, description: "Maps to size=large." }],
    tokens: ["color.brand.500"],
    a11y: "Same as Button.",
  },
];

export interface Gap {
  component: string;
  missing: string[];
}

export function readiness(components: Component[] = COMPONENTS) {
  const gaps: Gap[] = [];
  let checks = 0;
  let passed = 0;
  for (const c of components) {
    const missing: string[] = [];
    const check = (ok: boolean, what: string) => {
      checks++;
      if (ok) passed++;
      else missing.push(what);
    };
    check(Boolean(c.description), "description");
    check(Boolean(c.a11y), "a11y notes");
    check(c.status === "deprecated" || Boolean(c.example), "usage example");
    check(c.props.length > 0 && c.props.every((p) => p.description.length > 3), "prop descriptions");
    check(c.props.filter((p) => p.type === "enum").every((p) => (p.values?.length ?? 0) > 0), "enum values");
    check(c.tokens.every((t) => t in TOKENS), "known tokens");
    check(c.status !== "deprecated" || Boolean(c.replacedBy), "replacement for deprecated");
    check(Boolean(c.figma?.length), "Figma name mapping");
    if (missing.length) gaps.push({ component: c.name, missing });
  }
  return { score: Math.round((passed / checks) * 100), checks, passed, gaps };
}

export function llmsTxt(components: Component[] = COMPONENTS): string {
  const lines = ["# Design system component index", "", "One line per component. Fetch /api/components/<name> for props and tokens.", ""];
  for (const c of components) {
    const tail = c.status === "deprecated" ? ` DEPRECATED, use ${c.replacedBy}.` : "";
    lines.push(`- ${c.name} (${c.status}): ${c.description ?? "no description"}${tail}`);
  }
  return lines.join("\n") + "\n";
}
