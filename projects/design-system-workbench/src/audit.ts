import { contrast, Tokens } from "./tokens";

export interface ComponentSpec {
  iconOnlyButtonLabel: string;
  fieldLabel: string;
}

export interface Check {
  id: string;
  rule: string;
  detail: string;
  pass: boolean;
}

const TEXT_MIN = 4.5;
const UI_MIN = 3;

export function runAudit(t: Tokens, spec: ComponentSpec): Check[] {
  const ratio = (fg: string, bg: string, min: number, id: string, rule: string): Check => {
    const r = contrast(fg, bg);
    return { id, rule, detail: `${r.toFixed(2)}:1 (needs ${min}:1)`, pass: r >= min };
  };
  return [
    ratio(t.ink, t.surface, TEXT_MIN, "text", "Body text on surface (WCAG 1.4.3)"),
    ratio(t.muted, t.surface, TEXT_MIN, "muted", "Secondary text on surface (WCAG 1.4.3)"),
    ratio(t.brandInk, t.brand, TEXT_MIN, "button", "Button label on brand fill (WCAG 1.4.3)"),
    ratio(t.danger, t.surface, TEXT_MIN, "danger", "Error text on surface (WCAG 1.4.3)"),
    ratio(t.line, t.surface, UI_MIN, "border", "Input border on surface (WCAG 1.4.11)"),
    {
      id: "icon-name", rule: "Icon-only button has an accessible name (WCAG 4.1.2)",
      detail: spec.iconOnlyButtonLabel.trim() ? `aria-label="${spec.iconOnlyButtonLabel.trim()}"` : "no aria-label",
      pass: spec.iconOnlyButtonLabel.trim().length > 0,
    },
    {
      id: "field-label", rule: "Text field has a visible label (WCAG 3.3.2)",
      detail: spec.fieldLabel.trim() ? `label "${spec.fieldLabel.trim()}"` : "no label",
      pass: spec.fieldLabel.trim().length > 0,
    },
  ];
}

export function canPublish(checks: Check[]): boolean {
  return checks.every((c) => c.pass);
}
