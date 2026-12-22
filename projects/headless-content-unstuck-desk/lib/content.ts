export type Block = { _uid: string; component: string; [field: string]: unknown };
export type Story = { uuid: string; slug: string; name: string; content: Block };
export type Query = {
  token: string | null;
  version: string | null;
  resolve_relations: string | null;
  language: string | null;
  cv: string | null;
  by_uuids: string | null;
};
export type Reply = { status: number; body: Record<string, unknown> };

export const PUBLIC_TOKEN = "demo-public-token";
export const PREVIEW_TOKEN = "demo-preview-token";
export const LATEST_CV = "1042";
export const PINNED_CV = "1001";

const authors: Story[] = [
  { uuid: "a-7f3c", slug: "authors/ines", name: "Ines Duarte", content: { _uid: "x1", component: "author" } },
  { uuid: "a-91bd", slug: "authors/kofi", name: "Kofi Mensah", content: { _uid: "x2", component: "author" } },
];

const posts: Story[] = [
  {
    uuid: "p-2c81",
    slug: "journal/washed-vs-natural",
    name: "Washed or natural?",
    content: { _uid: "p1", component: "post", excerpt: "How processing changes the cup.", author: "a-7f3c" },
  },
  {
    uuid: "p-5e40",
    slug: "journal/brew-ratio",
    name: "A brew ratio you can remember",
    content: { _uid: "p2", component: "post", excerpt: "Sixty grams per litre, then adjust.", author: "a-91bd" },
  },
];

const home: Story = {
  uuid: "s-home",
  slug: "home",
  name: "Home",
  content: {
    _uid: "c0",
    component: "page",
    body: [
      { _uid: "c1", component: "hero", headline: "Winter roasts are here", headline__de: "Die Winterröstungen sind da", sub: "Roasted on Tuesdays, shipped on Wednesdays.", sub__de: "Dienstags geröstet, mittwochs verschickt." },
      { _uid: "c2", component: "testimonial", quote: "The only subscription we never paused.", quote__de: "Das einzige Abo, das wir nie pausiert haben.", by: "Café Lindqvist" },
      { _uid: "c3", component: "featured", title: "From the journal", title__de: "Aus dem Journal", posts: ["p-2c81", "p-5e40"] },
    ],
  },
};

const winterMenu: Story = {
  uuid: "s-menu",
  slug: "winter-menu",
  name: "Winter menu",
  content: {
    _uid: "m0",
    component: "page",
    body: [{ _uid: "m1", component: "hero", headline: "Winter menu", sub: "Cardamom latte, orange cold brew." }],
  },
};

const oldHome: Story = {
  ...home,
  content: {
    ...home.content,
    body: (home.content.body as Block[]).map((b) =>
      b.component === "hero" ? { ...b, headline: "Autumn roasts are here", headline__de: "Die Herbströstungen sind da" } : b,
    ),
  },
};

const published: Story[] = [home, ...posts, ...authors];
const drafts: Story[] = [...published, winterMenu];

function translate(value: unknown, language: string): unknown {
  if (Array.isArray(value)) return value.map((v) => translate(v, language));
  if (!value || typeof value !== "object") return value;
  const source = value as Record<string, unknown>;
  const out: Record<string, unknown> = {};
  for (const [key, v] of Object.entries(source)) {
    if (key.includes("__")) continue;
    out[key] = source[`${key}__${language}`] ?? translate(v, language);
  }
  return out;
}

/** Fills relation fields named "component.field", one level deep only. */
function resolve(story: Story, names: string[], pool: Story[], rels: Map<string, Story>) {
  const walk = (block: Block) => {
    for (const [field, value] of Object.entries(block)) {
      if (!Array.isArray(value) && typeof value !== "string") continue;
      if (names.includes(`${block.component}.${field}`)) {
        for (const id of [value].flat()) {
          const hit = pool.find((s) => s.uuid === id);
          if (hit) rels.set(hit.uuid, hit);
        }
      } else if (Array.isArray(value)) {
        value.forEach((v) => v && typeof v === "object" && walk(v as Block));
      }
    }
  };
  walk(story.content);
}

export function deliver(slug: string | null, q: Query): Reply {
  if (q.token !== PUBLIC_TOKEN && q.token !== PREVIEW_TOKEN) return { status: 401, body: { error: "Unauthorized" } };
  const version = q.version ?? "published";
  if (version !== "published" && version !== "draft")
    return { status: 422, body: { error: "version must be draft or published" } };
  if (version === "draft" && q.token !== PREVIEW_TOKEN)
    return { status: 401, body: { error: "This token cannot read drafts. Use a preview token." } };

  const language = q.language || "en";
  const stale = version === "published" && q.cv === PINNED_CV;
  const pool = (version === "draft" ? drafts : published).map((s) => (stale && s.uuid === home.uuid ? oldHome : s));
  const out = (s: Story) => translate(s, language) as Story;
  const cv = Number(stale ? PINNED_CV : LATEST_CV);

  if (slug === null) {
    const wanted = (q.by_uuids ?? "").split(",").filter(Boolean);
    return { status: 200, body: { stories: pool.filter((s) => wanted.includes(s.uuid)).map(out), cv } };
  }
  const story = pool.find((s) => s.slug === slug);
  if (!story) return { status: 404, body: { error: `No ${version} story at "${slug}"` } };
  const rels = new Map<string, Story>();
  resolve(story, (q.resolve_relations ?? "").split(",").filter(Boolean), pool, rels);
  return { status: 200, body: { story: out(story), rels: [...rels.values()].map(out), cv } };
}
