import { PGlite } from "@electric-sql/pglite";
import type { Memory } from "./data";

export const SCHEMA = `
create table memory (
  id text primary key,
  member text not null,
  kind text not null check (kind in ('goal','commitment','preference','event','boundary')),
  text text not null check (length(text) between 1 and 300),
  topics text not null default '',
  age int not null check (age >= 0),
  outdated boolean not null default false,
  blocked boolean not null default false,
  search tsvector generated always as
    (setweight(to_tsvector('english', text), 'A') || setweight(to_tsvector('english', topics), 'B')) stored
);
create index memory_member on memory (member);
create index memory_search on memory using gin (search);
`;

export async function openDb(memories: Memory[]): Promise<PGlite> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  for (const m of memories) await addMemory(db, m);
  return db;
}

export async function addMemory(db: PGlite, m: Memory): Promise<void> {
  await db.query(
    "insert into memory (id, member, kind, text, topics, age, outdated, blocked) values ($1,$2,$3,$4,$5,$6,$7,$8)",
    [m.id, m.member, m.kind, m.text, m.topics, m.age, m.outdated, m.blocked],
  );
}

export async function setFlag(db: PGlite, id: string, flag: "outdated" | "blocked", value: boolean): Promise<void> {
  const column = flag === "outdated" ? "outdated" : "blocked";
  await db.query(`update memory set ${column} = $2 where id = $1`, [id, value]);
}

export async function listMemories(db: PGlite, member: string): Promise<Memory[]> {
  const r = await db.query<Memory>(
    "select id, member, kind, text, topics, age, outdated, blocked from memory where member = $1 order by age, id",
    [member],
  );
  return r.rows;
}
