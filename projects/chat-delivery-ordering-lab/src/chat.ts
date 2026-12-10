import type { PGlite } from "@electric-sql/pglite";

export type Guards = { idempotentSend: boolean; serverOrder: boolean; monotonicRead: boolean; smartPush: boolean };
export const ALL_ON: Guards = { idempotentSend: true, serverOrder: true, monotonicRead: true, smartPush: true };
export const ALL_OFF: Guards = { idempotentSend: false, serverOrder: false, monotonicRead: false, smartPush: false };

export type Message = { id: number; seq: number; sender: string; client_msg_id: string; body: string; client_sent_at: number };
export type Send = { conversation: string; sender: string; clientMsgId: string; body: string; clientSentAt: number };

export class Chat {
  readonly db: PGlite;
  readonly guards: Guards;
  constructor(db: PGlite, guards: Guards) {
    this.db = db;
    this.guards = guards;
  }

  async send(s: Send): Promise<{ message: Message; deduped: boolean }> {
    return this.db.transaction(async (tx) => {
      await tx.query("insert into conversations (id) values ($1) on conflict do nothing", [s.conversation]);
      // The row lock taken here serialises senders per conversation, so seq has no gaps or ties
      // and a concurrent retry cannot pass the key check below.
      const { rows } = await tx.query<{ last_seq: number }>(
        "update conversations set last_seq = last_seq + 1 where id = $1 returning last_seq", [s.conversation]);
      if (this.guards.idempotentSend) {
        const seen = await tx.query<Message>(
          `select m.* from send_keys k join messages m on m.id = k.message_id
            where k.conversation_id = $1 and k.sender = $2 and k.client_msg_id = $3`,
          [s.conversation, s.sender, s.clientMsgId]);
        if (seen.rows[0]) {
          await tx.query("update conversations set last_seq = last_seq - 1 where id = $1", [s.conversation]);
          return { message: seen.rows[0], deduped: true };
        }
      }
      const inserted = await tx.query<Message>(
        `insert into messages (conversation_id, seq, sender, client_msg_id, body, client_sent_at)
         values ($1, $2, $3, $4, $5, $6) returning *`,
        [s.conversation, rows[0].last_seq, s.sender, s.clientMsgId, s.body, s.clientSentAt]);
      const message = inserted.rows[0];
      if (this.guards.idempotentSend)
        await tx.query("insert into send_keys values ($1, $2, $3, $4)", [s.conversation, s.sender, s.clientMsgId, message.id]);
      return { message, deduped: false };
    });
  }

  async after(conversation: string, seq: number): Promise<Message[]> {
    const { rows } = await this.db.query<Message>(
      "select * from messages where conversation_id = $1 and seq > $2 order by seq limit 200", [conversation, seq]);
    return rows;
  }

  async markRead(conversation: string, member: string, seq: number): Promise<number> {
    const next = this.guards.monotonicRead ? "greatest(read_state.read_seq, excluded.read_seq)" : "excluded.read_seq";
    const { rows } = await this.db.query<{ read_seq: number }>(
      `insert into read_state values ($1, $2, $3)
       on conflict (conversation_id, member) do update set read_seq = ${next} returning read_seq`,
      [conversation, member, seq]);
    return rows[0].read_seq;
  }

  async unread(conversation: string, member: string): Promise<number> {
    const { rows } = await this.db.query<{ n: number }>(
      `select count(*)::int as n from messages m
        where m.conversation_id = $1 and m.sender <> $2
          and m.seq > coalesce((select read_seq from read_state where conversation_id = $1 and member = $2), 0)`,
      [conversation, member]);
    return rows[0].n;
  }

  /** Returns true when a push notification was sent. */
  async notify(conversation: string, member: string, message: Message, connected: boolean): Promise<boolean> {
    if (this.guards.smartPush) {
      if (connected) return false;
      const { rows } = await this.db.query(
        `select 1 from pushes where member = $1 and message_id = $2
         union all select 1 from read_state where conversation_id = $3 and member = $1 and read_seq >= $4`,
        [member, message.id, conversation, message.seq]);
      if (rows.length) return false;
    }
    await this.db.query("insert into pushes (member, message_id) values ($1, $2)", [member, message.id]);
    return true;
  }
}
