import { classify } from "./classify";
import type { Db } from "./db";

export class Refused extends Error {
  constructor(message: string, readonly status: number, readonly code: string) {
    super(message);
  }
}

export interface Erratum {
  id: number;
  page: number;
  line: number;
  original: string;
  replacement: string;
  kind: "typo" | "substantive";
  reason: string | null;
  status: "pending" | "accepted" | "rejected";
}

interface TranscriptRow {
  id: string;
  case_name: string;
  witness: string;
  read_deadline: string;
  certified_at: string | null;
  days_left: number;
}

interface PgError {
  code?: string;
}

export class Desk {
  constructor(private db: Db) {}

  async list() {
    const { rows } = await this.db.query<{ id: string; witness: string; case_name: string; days_left: number; certified: boolean }>(
      `select id, witness, case_name, (read_deadline - current_date)::int as days_left, certified_at is not null as certified
       from transcripts order by id`,
    );
    return rows;
  }

  private async transcript(id: string): Promise<TranscriptRow> {
    const { rows } = await this.db.query<TranscriptRow>(
      `select id, case_name, witness, read_deadline::text, certified_at::text, (read_deadline - current_date)::int as days_left
       from transcripts where id = $1`,
      [id],
    );
    if (!rows[0]) throw new Refused("No such transcript.", 404, "not_found");
    return rows[0];
  }

  async view(id: string) {
    const t = await this.transcript(id);
    const lines = (
      await this.db.query<{ page: number; line: number; speaker: string; body: string }>(
        "select page, line, speaker, body from lines where transcript_id = $1 order by page, line",
        [id],
      )
    ).rows;
    const errata = (
      await this.db.query<Erratum>(
        `select id, page, line, original, replacement, kind::text, reason, status::text
         from errata where transcript_id = $1 order by id`,
        [id],
      )
    ).rows;
    const audit = (
      await this.db.query<{ at: string; event: string; detail: string }>(
        "select at::text, event, detail from audit where transcript_id = $1 order by id",
        [id],
      )
    ).rows;
    return { transcript: t, lines, errata, audit };
  }

  async submit(id: string, page: number, line: number, replacement: string, reason: string | null) {
    const t = await this.transcript(id);
    if (t.certified_at) throw new Refused("This transcript is certified. No further changes are accepted.", 409, "certified");
    if (t.days_left < 0) {
      throw new Refused(`The 30-day review window closed ${-t.days_left} days ago (${t.read_deadline}).`, 409, "window_closed");
    }
    const text = replacement.trim();
    try {
      return await this.db.transaction(async (tx) => {
        const cur = await tx.query<{ body: string }>(
          "select body from lines where transcript_id = $1 and page = $2 and line = $3 for update",
          [id, page, line],
        );
        if (!cur.rows[0]) throw new Refused(`There is no page ${page}, line ${line}.`, 404, "no_such_line");
        const original = cur.rows[0].body;
        if (text === original) throw new Refused("The new wording is the same as the transcript.", 422, "no_change");
        const { kind, why } = classify(original, text);
        const ins = await tx.query<{ id: number }>(
          `insert into errata (transcript_id, page, line, original, replacement, kind, reason)
           values ($1,$2,$3,$4,$5,$6::erratum_kind,$7) returning id`,
          [id, page, line, original, text, kind, reason?.trim() || null],
        );
        await tx.query("insert into audit (transcript_id, event, detail) values ($1,'submitted',$2)", [
          id,
          `page ${page}:${line} classed ${kind} (${why})`,
        ]);
        return { id: ins.rows[0].id, kind, why };
      });
    } catch (e) {
      throw this.translate(e);
    }
  }

  private translate(e: unknown): unknown {
    const code = (e as PgError).code;
    if (code === "23514") return new Refused("A substantive change needs a stated reason of at least ten characters.", 422, "reason_required");
    if (code === "23505") return new Refused("That line already has a change waiting for a decision.", 409, "already_pending");
    if (code === "P0001") return new Refused("This transcript is certified. No further changes are accepted.", 409, "certified");
    return e;
  }

  async decide(erratumId: number, decision: "accept" | "reject") {
    return this.db.transaction(async (tx) => {
      const r = await tx.query<{ id: number; transcript_id: string; page: number; line: number; replacement: string; status: string; certified: boolean }>(
        `select e.id, e.transcript_id, e.page, e.line, e.replacement, e.status::text,
                t.certified_at is not null as certified
         from errata e join transcripts t on t.id = e.transcript_id where e.id = $1 for update of e`,
        [erratumId],
      );
      const e = r.rows[0];
      if (!e) throw new Refused("No such change.", 404, "not_found");
      if (e.certified) throw new Refused("This transcript is certified.", 409, "certified");
      if (e.status !== "pending") throw new Refused(`That change was already ${e.status}.`, 409, "already_decided");
      const status = decision === "accept" ? "accepted" : "rejected";
      await tx.query("update errata set status = $2::erratum_status, decided_at = now() where id = $1", [erratumId, status]);
      await tx.query("insert into audit (transcript_id, event, detail) values ($1,$2,$3)", [
        e.transcript_id,
        status,
        `page ${e.page}:${e.line}`,
      ]);
      return { id: erratumId, status };
    });
  }

  async certify(id: string) {
    return this.db.transaction(async (tx) => {
      const t = await tx.query<{ certified_at: string | null }>("select certified_at::text from transcripts where id = $1 for update", [id]);
      if (!t.rows[0]) throw new Refused("No such transcript.", 404, "not_found");
      if (t.rows[0].certified_at) throw new Refused("Already certified.", 409, "certified");
      const open = await tx.query<{ page: number; line: number }>(
        "select page, line from errata where transcript_id = $1 and status = 'pending' order by page, line",
        [id],
      );
      if (open.rows.length) {
        const where = open.rows.map((r) => `${r.page}:${r.line}`).join(", ");
        throw new Refused(`${open.rows.length} change(s) still need a decision (${where}).`, 409, "pending_errata");
      }
      await tx.query("update transcripts set certified_at = now() where id = $1", [id]);
      await tx.query("insert into audit (transcript_id, event, detail) values ($1,'certified','transcript locked')", [id]);
      return { id, certified: true };
    });
  }
}
