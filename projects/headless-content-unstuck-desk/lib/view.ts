import { PINNED_CV, PREVIEW_TOKEN, PUBLIC_TOKEN, type Block, type Reply, type Story } from "./content";

export type Settings = {
  token: "public" | "preview";
  version: "published" | "draft";
  resolve: "" | "featured.posts" | "featured.posts,post.author";
  language: "en" | "de";
  cv: "latest" | "pinned";
  mapKey: "testimonials" | "testimonial";
  authors: "none" | "second-request";
};

export type Get = (path: string) => Promise<Reply>;
export type PostCard = { id: string; title: string | null; excerpt: string; author: string };
export type Section =
  | { kind: "hero"; headline: string; sub: string }
  | { kind: "quote"; quote: string; by: string }
  | { kind: "posts"; title: string; posts: PostCard[] }
  | { kind: "skipped"; component: string };
export type Page = { status: number; error: string; sections: Section[]; requests: string[]; raw: unknown };

export function storyPath(slug: string, s: Settings): string {
  const p = new URLSearchParams({ token: s.token === "public" ? PUBLIC_TOKEN : PREVIEW_TOKEN, version: s.version });
  if (s.resolve) p.set("resolve_relations", s.resolve);
  if (s.language !== "en") p.set("language", s.language);
  if (s.cv === "pinned") p.set("cv", PINNED_CV);
  return `/api/cdn/stories/${slug}?${p}`;
}

export async function loadPage(slug: string, s: Settings, get: Get): Promise<Page> {
  const path = storyPath(slug, s);
  const reply = await get(path);
  const requests = [path];
  const page: Page = { status: reply.status, error: String(reply.body.error ?? ""), sections: [], requests, raw: reply.body };
  if (reply.status !== 200) return page;

  const story = reply.body.story as Story;
  const rels = new Map((reply.body.rels as Story[]).map((r) => [r.uuid, r]));
  const names = new Map<string, string>();
  if (s.authors === "second-request") {
    const ids = [...rels.values()].map((r) => r.content.author).filter(Boolean);
    if (ids.length) {
      const p = new URLSearchParams(path.split("?")[1]);
      p.delete("resolve_relations");
      p.set("by_uuids", ids.join(","));
      const second = `/api/cdn/stories?${p}`;
      requests.push(second);
      for (const a of ((await get(second)).body.stories as Story[] | undefined) ?? []) names.set(a.uuid, a.name);
    }
  }

  const map: Record<string, (b: Block) => Section> = {
    hero: (b) => ({ kind: "hero", headline: String(b.headline), sub: String(b.sub) }),
    [s.mapKey]: (b) => ({ kind: "quote", quote: String(b.quote), by: String(b.by) }),
    featured: (b) => ({
      kind: "posts",
      title: String(b.title ?? "From the journal"),
      posts: (b.posts as string[]).map((id) => {
        const post = rels.get(id);
        const author = String(post?.content.author ?? "");
        return { id, title: post?.name ?? null, excerpt: String(post?.content.excerpt ?? ""), author: names.get(author) ?? author };
      }),
    }),
  };
  page.sections = ((story.content.body as Block[]) ?? []).map((b) =>
    map[b.component] ? map[b.component](b) : { kind: "skipped", component: b.component },
  );
  return page;
}
