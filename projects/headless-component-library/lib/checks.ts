import { specFor, type PageContent } from "./model";

export interface Finding {
  sectionId: string;
  prop: string;
  level: "blocker" | "advice";
  area: "Accessibility" | "SEO" | "Content" | "Design";
  message: string;
  plain: string;
}

const vague = /^(click here|here|learn more|read more|submit)$/i;

export function check(page: PageContent): Finding[] {
  const found: Finding[] = [];
  const add = (sectionId: string, prop: string, level: Finding["level"], area: Finding["area"], message: string, plain: string) =>
    found.push({ sectionId, prop, level, area, message, plain });

  for (const section of page.sections) {
    const spec = specFor(section.kind);
    for (const prop of spec.props) {
      const value = section.props[prop.name]?.trim() ?? "";
      if (!value && prop.required) {
        const alt = prop.name === "imageAlt";
        add(section.id, prop.name, "blocker", alt ? "Accessibility" : "Content",
          `${spec.component}: ${prop.label} is empty`,
          alt ? "People using a screen reader cannot tell what the main picture shows." : `The ${spec.component} section has a gap where ${prop.label.toLowerCase()} should be.`);
      } else if (prop.max && value.length > prop.max) {
        add(section.id, prop.name, "advice", "Design",
          `${spec.component}: ${prop.label} is ${value.length} characters, design limit ${prop.max}`,
          `The ${prop.label.toLowerCase()} is longer than the design allows for and will push content down on phones.`);
      }
    }
    if (section.kind === "callToAction" && vague.test(section.props.buttonLabel?.trim() ?? "")) {
      add(section.id, "buttonLabel", "blocker", "Accessibility",
        `${spec.component}: "${section.props.buttonLabel.trim()}" does not say where the button goes`,
        "The button does not tell visitors or search engines what happens when they press it.");
    }
  }
  const heroes = page.sections.filter((s) => s.kind === "hero").length;
  if (heroes !== 1) add(page.sections[0]?.id ?? "", "heading", "blocker", "SEO", `Page has ${heroes} main headings, needs exactly one`, "Search engines cannot tell what the page is about.");
  if (page.title.length > 60) add("", "title", "advice", "SEO", `Page title is ${page.title.length} characters, search results cut at about 60`, "The page title will be cut off in search results.");
  if (page.description.length > 160) add("", "description", "advice", "SEO", "Meta description is over 160 characters", "The search result summary will be cut off.");
  return found;
}

export function clientNote(page: PageContent, findings: Finding[]): string {
  const name = page.slug === "/" ? "home" : page.slug.slice(1);
  if (!findings.length) return `The ${name} page is ready to publish.`;
  const blockers = findings.filter((f) => f.level === "blocker");
  const rest = findings.filter((f) => f.level === "advice");
  const part = (title: string, list: Finding[]) => (list.length ? [title, ...list.map((f) => `- ${f.plain}`)] : []);
  return [
    `The ${name} page ${blockers.length ? "is not ready to publish yet" : "can be published"}.`,
    ...part("Needed before launch:", blockers),
    ...part("Worth improving:", rest),
  ].join("\n");
}
