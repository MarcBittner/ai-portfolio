import { buildSchema, graphql } from "graphql";
import { frontPage, type Article } from "./content";
import { correctionsFor } from "./corrections";
import { isEdition } from "./editions";
import { canonicalUrl } from "./seo";

const schema = buildSchema(`
  type Correction { at: String!, note: String! }
  type Article {
    slug: String!, kind: String!, section: String!, headline: String!, dek: String!,
    author: String!, published: String!, canonical: String!, corrections: [Correction!]!
  }
  type Query { frontPage(edition: String!, first: Int = 10): [Article!]! }
`);

export function toApiArticle(a: Article) {
  return {
    slug: a.slug,
    kind: a.kind,
    section: a.section,
    headline: a.headline,
    dek: a.dek,
    author: a.author,
    published: a.published,
    canonical: canonicalUrl(a),
    corrections: correctionsFor(a.slug),
  };
}

const rootValue = {
  frontPage({ edition, first }: { edition: string; first: number }) {
    if (!isEdition(edition)) throw new Error("unknown edition");
    return frontPage(edition).slice(0, Math.max(0, first)).map(toApiArticle);
  },
};

export const MAX_QUERY_LENGTH = 2000;

export function runQuery(query: string) {
  return graphql({ schema, source: query, rootValue });
}
