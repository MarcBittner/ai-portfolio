import type { Settings } from "./view";
import type { Ticket } from "./tickets";

export function sample(t: Ticket, s: Settings): string {
  if (t.id === "component")
    return `const components = {\n  hero: Hero,\n  ${s.mapKey}: Testimonial,\n  featured: Featured,\n};\n\nexport const Block = ({ blok }) => {\n  const Component = components[blok.component];\n  if (!Component) {\n    return process.env.NODE_ENV === "development" ? <p>Unmapped: {blok.component}</p> : null;\n  }\n  return <Component blok={blok} />;\n};`;
  const draft = s.version === "draft";
  const lines = [
    `const params = new URLSearchParams({`,
    `  token: process.env.${draft ? "CMS_PREVIEW_TOKEN" : "CMS_PUBLIC_TOKEN"}!,`,
    `  version: "${s.version}",`,
    ...(s.resolve ? [`  resolve_relations: "${s.resolve.replace(",post.author", "")}",`] : []),
    ...(t.id === "language" ? [`  language: locale,`] : []),
    `});`,
    `const res = await fetch(\`\${process.env.CMS_API}/stories/${t.slug}?\${params}\`, {`,
    draft ? `  cache: "no-store",` : `  next: { revalidate: 60 },`,
    `});`,
    `if (res.status === 404) notFound();`,
    `const { story, rels } = await res.json();`,
  ];
  if (t.id === "two-levels")
    lines.push(
      ``,
      `const ids = rels.map((post) => post.content.author).join(",");`,
      `const authorParams = new URLSearchParams({ token: params.get("token")!, by_uuids: ids });`,
      `const { stories: authors } = await (await fetch(\`\${process.env.CMS_API}/stories?\${authorParams}\`)).json();`,
    );
  return lines.join("\n");
}

export function template(t: Ticket): string {
  return `Hi ${t.who}, I reproduced this. ${t.cause} The code below is the change. Tell me if you still see it after that.`;
}

export function problem(text: string, t: Ticket): string {
  const need: Record<string, RegExp> = {
    "draft-404": /draft/i,
    relations: /resolve_relations/,
    language: /language/i,
    component: /testimonial/i,
    stale: /\bcv\b|cache version/i,
    "two-levels": /by_uuids/,
  };
  if (!need[t.id].test(text)) return "The draft left out the actual fix";
  if (/https?:\/\//i.test(text)) return "The draft made up a link";
  if (text.includes("```")) return "The draft wrote its own code";
  if (text.length > 900) return "The draft was too long";
  return "";
}
