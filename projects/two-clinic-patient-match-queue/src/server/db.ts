import pg from 'pg';

const schema = `
create table if not exists workspace (id text primary key, chart_down boolean not null default false, round int not null default 0, resend jsonb, used_at timestamptz not null default now());
create table if not exists message (ws text references workspace on delete cascade, source text, message_id text, seq bigserial, raw jsonb not null, kind text, subject text, stopped_reason text, deliveries int not null default 1, primary key (ws, source, message_id));
create table if not exists applied (ws text references workspace on delete cascade, source text, message_id text, primary key (ws, source, message_id));
create table if not exists record (ws text references workspace on delete cascade, source text, local_id text, seq bigserial, data jsonb not null, person bigint, held_against jsonb, held_rule jsonb, message_id text not null, primary key (ws, source, local_id));
create table if not exists visit (ws text references workspace on delete cascade, source text, visit_id text, local_id text not null, day date not null, reason text not null, message_id text not null, waited boolean not null default false, primary key (ws, source, visit_id));
create table if not exists link (id bigserial primary key, ws text references workspace on delete cascade, source text, local_id text, prev_person bigint, prev_held jsonb, prev_rule jsonb, by_whom text not null, rule text not null, undone boolean not null default false);
create table if not exists log (id bigserial primary key, ws text references workspace on delete cascade, source text, message_id text, at timestamptz not null default clock_timestamp(), line text not null);
create index if not exists log_by_message on log (ws, source, message_id, id);
create sequence if not exists person_id;
`;

export type Db = pg.Pool;
export type Tx = pg.PoolClient;

pg.types.setTypeParser(1082, (v) => v);

export async function openDb(url: string): Promise<Db> {
  const db = new pg.Pool({ connectionString: url, max: 6 });
  await transaction(db, async (tx) => {
    await tx.query('select pg_advisory_xact_lock(4711)');
    await tx.query(schema);
  });
  return db;
}

export async function transaction<T>(db: Db, work: (tx: Tx) => Promise<T>): Promise<T> {
  const tx = await db.connect();
  try {
    await tx.query('begin');
    const out = await work(tx);
    await tx.query('commit');
    return out;
  } catch (error) {
    await tx.query('rollback').catch(() => {});
    throw error;
  } finally {
    tx.release();
  }
}

/** The one id that follows a message: its clinic and the clinic's own message number. */
export async function trace(db: Db | Tx, ws: string, source: string, messageId: string, line: string) {
  await db.query('insert into log (ws, source, message_id, line) values ($1,$2,$3,$4)', [ws, source, messageId, line]);
  await db.query(
    'delete from log where ws=$1 and source=$2 and message_id=$3 and id not in (select id from log where ws=$1 and source=$2 and message_id=$3 order by id desc limit 40)',
    [ws, source, messageId]);
  if (process.env.LOG_LINES !== 'off') console.log(JSON.stringify({ trace: `${source}/${messageId}`, line }));
}
