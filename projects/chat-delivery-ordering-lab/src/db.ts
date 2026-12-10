import { PGlite } from "@electric-sql/pglite";

const SCHEMA = `
create table conversations (
  id text primary key,
  last_seq int not null default 0
);
create table messages (
  id serial primary key,
  conversation_id text not null references conversations(id),
  seq int not null,
  sender text not null,
  client_msg_id text not null,
  body text not null,
  client_sent_at int not null,
  unique (conversation_id, seq)
);
create table send_keys (
  conversation_id text not null,
  sender text not null,
  client_msg_id text not null,
  message_id int not null,
  primary key (conversation_id, sender, client_msg_id)
);
create table read_state (
  conversation_id text not null,
  member text not null,
  read_seq int not null default 0,
  primary key (conversation_id, member)
);
create table pushes (
  id serial primary key,
  member text not null,
  message_id int not null
);`;

export async function openDb(): Promise<PGlite> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  return db;
}

export async function resetDb(db: PGlite): Promise<void> {
  await db.exec("truncate pushes, read_state, send_keys, messages, conversations restart identity cascade");
}
