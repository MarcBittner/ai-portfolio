import type { Page, Section, Settings } from "./view";

export type Ticket = {
  id: string;
  channel: string;
  who: string;
  title: string;
  message: string;
  slug: string;
  start: Settings;
  want: string;
  passes: (page: Page, s: Settings) => boolean;
  cause: string;
  topic: string;
  gap?: string;
};

const base: Settings = {
  token: "public",
  version: "published",
  resolve: "featured.posts",
  language: "en",
  cv: "latest",
  mapKey: "testimonial",
  authors: "second-request",
};

const section = <K extends Section["kind"]>(page: Page, kind: K) =>
  page.sections.find((x): x is Extract<Section, { kind: K }> => x.kind === kind);

export const TICKETS: Ticket[] = [
  {
    id: "draft-404",
    channel: "Discord #help",
    who: "Priya",
    title: "New page is a 404 on my preview site",
    message: "I made a Winter menu page an hour ago. I can see it in the editor, but my preview deployment gives a 404. What am I doing wrong?",
    slug: "winter-menu",
    start: base,
    want: "The preview site shows the Winter menu page.",
    passes: (p) => section(p, "hero")?.headline === "Winter menu",
    cause: "The page has never been published. The preview site has to ask for version=draft, and only a preview token may read drafts.",
    topic: "Tutorial: draft and published, and which token reads which",
  },
  {
    id: "relations",
    channel: "GitHub issue",
    who: "Tomás",
    title: "Featured posts show up as random IDs",
    message: "My journal section prints things like p-2c81 where the post titles should be. The posts are definitely linked in the editor.",
    slug: "home",
    start: { ...base, resolve: "" },
    want: "Both posts show their titles.",
    passes: (p) => section(p, "posts")?.posts.every((x) => x.title !== null) === true,
    cause: "A relation field holds IDs. The request has to name it in resolve_relations (featured.posts) so the linked stories come back with the page.",
    topic: "Code sample: rendering relation fields",
  },
  {
    id: "language",
    channel: "Forum",
    who: "Mei",
    title: "/de/ pages are still in English",
    message: "I added German translations for every field and built a /de/ route. It renders, but all the text is English.",
    slug: "home",
    start: base,
    want: "The hero headline is in German.",
    passes: (p) => section(p, "hero")?.headline === "Die Winterröstungen sind da",
    cause: "The route's locale never reached the API. Translated fields are only returned when the request passes language=de.",
    topic: "Guide: field translations with the Next.js [locale] segment",
  },
  {
    id: "component",
    channel: "Discord #nextjs",
    who: "Sam",
    title: "The testimonial block just disappears",
    message: "No error anywhere. Hero renders, journal renders, but the testimonial between them is simply not on the page.",
    slug: "home",
    start: { ...base, mapKey: "testimonials" },
    want: "The testimonial is on the page.",
    passes: (p) => section(p, "quote") !== undefined,
    cause: "The front end maps component names to React components. The CMS calls it testimonial; the map key said testimonials, so the block was skipped without an error.",
    topic: "Docs: show a visible placeholder for unmapped components in development",
  },
  {
    id: "stale",
    channel: "Support email",
    who: "Noor",
    title: "I published, but the site shows the old headline",
    message: "We switched the headline to the winter one and hit Publish. The API still gives my site the autumn text.",
    slug: "home",
    start: { ...base, cv: "pinned" },
    want: "The site shows the winter headline.",
    passes: (p, s) => s.cv === "latest" && section(p, "hero")?.headline.includes("Winter") === true,
    cause: "The build saved an old cache version (cv) and kept sending it. Drop the saved value, or read the current one at request time.",
    topic: "Tutorial: caching, cv and Next.js revalidation",
  },
  {
    id: "two-levels",
    channel: "GitHub issue",
    who: "Lars",
    title: "Post authors are still IDs after resolving",
    message: "Posts resolve fine, but each post's author is still an ID. I added post.author to resolve_relations and nothing changed.",
    slug: "home",
    start: { ...base, resolve: "featured.posts,post.author", authors: "none" },
    want: "Each post shows its author's name.",
    passes: (p) => section(p, "posts")?.posts.every((x) => x.title !== null && !x.author.startsWith("a-")) === true,
    cause: "This delivery API resolves one level only. Asking for post.author does nothing. Fetch the authors in a second request with by_uuids.",
    topic: "Recipe: resolving a second level with by_uuids",
    gap: "resolve_relations stops at one level and ignores deeper names without any warning. Proposal: resolve two levels, or return a warning that names the ignored field.",
  },
];
