import type { Block, Draft } from "./content";
import { specFor, type Kind, type PageContent, type Source } from "./model";

export const sourceNames: Record<Source, string> = { sanity: "Sanity", contentful: "Contentful" };

interface SanityBlock {
  _key: string;
  _type: string;
  [field: string]: unknown;
}

interface ContentfulEntry {
  sys: { id: string; contentType: { sys: { id: string } } };
  fields: Record<string, unknown>;
}

const sanityField: Record<string, string> = {
  heading: "headline",
  body: "standfirst",
  imageSrc: "image.asset.url",
  imageAlt: "image.alt",
  items: "points",
  quote: "quote",
  author: "attribution",
  buttonLabel: "cta.label",
  href: "cta.href",
};

const contentfulField: Record<string, string> = {
  heading: "title",
  body: "subtitle",
  imageSrc: "media.fields.file.url",
  imageAlt: "media.fields.description",
  items: "entries",
  quote: "quoteText",
  author: "quoteBy",
  buttonLabel: "buttonText",
  href: "buttonUrl",
};

export const fieldPath = (source: Source, prop: string): string =>
  source === "sanity" ? sanityField[prop] : `fields.${contentfulField[prop]}`;

const snake = (kind: Kind) => kind.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);

function write(target: Record<string, unknown>, path: string, value: unknown) {
  const keys = path.split(".");
  let node = target;
  for (const key of keys.slice(0, -1)) node = (node[key] ??= {}) as Record<string, unknown>;
  node[keys[keys.length - 1]] = value;
}

function read(target: unknown, path: string): unknown {
  return path.split(".").reduce<unknown>((node, key) => (node as Record<string, unknown> | undefined)?.[key], target);
}

const lines = (value: string) =>
  value.split("\n").filter((l) => l.trim()).map((l) => {
    const [title, ...rest] = l.split(":");
    return { title: title.trim(), detail: rest.join(":").trim() };
  });

const joined = (value: unknown) =>
  ((value as { title: string; detail: string }[] | undefined) ?? [])
    .map((i) => (i.detail ? `${i.title}: ${i.detail}` : i.title))
    .join("\n");

export function toSanity(block: Block): SanityBlock {
  const out: SanityBlock = { _key: block.id, _type: snake(block.kind) };
  for (const [prop, value] of Object.entries(block.values)) write(out, sanityField[prop], prop === "items" ? lines(value) : value);
  return out;
}

export function toContentful(block: Block): ContentfulEntry {
  const out: ContentfulEntry = { sys: { id: block.id, contentType: { sys: { id: block.kind } } }, fields: {} };
  for (const [prop, value] of Object.entries(block.values)) write(out.fields, contentfulField[prop], prop === "items" ? lines(value) : value);
  return out;
}

function collect(kind: Kind, lookup: (prop: string) => unknown) {
  return Object.fromEntries(
    specFor(kind).props.map(({ name }) => {
      const value = lookup(name);
      return [name, name === "items" ? joined(value) : String(value ?? "")];
    }),
  );
}

export function fromSanity(raw: SanityBlock) {
  const kind = raw._type.replace(/-([a-z])/g, (_, c: string) => c.toUpperCase()) as Kind;
  return { id: raw._key, kind, props: collect(kind, (p) => read(raw, sanityField[p])) };
}

export function fromContentful(raw: ContentfulEntry) {
  const kind = raw.sys.contentType.sys.id as Kind;
  return { id: raw.sys.id, kind, props: collect(kind, (p) => read(raw.fields, contentfulField[p])) };
}

export const raw = (source: Source, block: Block) => (source === "sanity" ? toSanity(block) : toContentful(block));

export function loadPage(source: Source, draft: Draft): PageContent {
  const sections = draft.blocks.map((b) => (source === "sanity" ? fromSanity(toSanity(b)) : fromContentful(toContentful(b))));
  return { slug: draft.slug, title: draft.title, description: draft.description, sections };
}
