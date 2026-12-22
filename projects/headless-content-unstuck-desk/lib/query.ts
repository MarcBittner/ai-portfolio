import type { Query } from "./content";

export function query(url: string): Query {
  const p = new URL(url).searchParams;
  return {
    token: p.get("token"),
    version: p.get("version"),
    resolve_relations: p.get("resolve_relations"),
    language: p.get("language"),
    cv: p.get("cv"),
    by_uuids: p.get("by_uuids"),
  };
}
