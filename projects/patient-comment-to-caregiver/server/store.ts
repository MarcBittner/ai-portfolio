import { ConflictException, HttpException, NotFoundException, UnprocessableEntityException } from "@nestjs/common";
import { randomUUID } from "node:crypto";
import mysql, { type Pool, type PoolConnection, type ResultSetHeader, type RowDataPacket } from "mysql2/promise";
import { check, type Answer, type Piece } from "./check.js";
import type { Caregiver, Shift, Visit } from "./people.js";
import { proposeByRules } from "./propose.js";
import { sampleCaregivers, sampleVisits } from "./sample.js";
import { SCHEMA } from "./schema.js";

export const POINTS = 10;
const MAX_SPACES = 300;
const MAX_COMMENTS = 40;

type Row = RowDataPacket;
type Detail = Omit<Piece, "route" | "caregiverIds">;
export type Decision = { action: "send" | "manager" | "safety" | "drop" | "read"; caregiverIds?: string[] };

export class Store {
  private constructor(private readonly pool: Pool) {}

  static async open(url: string): Promise<Store> {
    // A new MySQL 8.4 asks for its public key at the first login. Without TLS that is safe only on this machine.
    const local = ["127.0.0.1", "localhost", "[::1]"].includes(new URL(url).hostname);
    const pool = mysql.createPool({ uri: url, connectionLimit: 12, charset: "utf8mb4", multipleStatements: false, allowPublicKeyRetrieval: local });
    for (let i = 0; ; i++) {
      try {
        for (const sql of SCHEMA) await pool.query(sql);
        return new Store(pool);
      } catch (e) {
        const code = (e as { code?: string }).code ?? "";
        if (i >= 100 || !/ECONNREFUSED|PROTOCOL_CONNECTION_LOST|ECONNRESET|ENOENT/.test(code)) throw e;
        await new Promise((r) => setTimeout(r, 200));
      }
    }
  }

  close() {
    return this.pool.end();
  }

  async ping() {
    await this.pool.query("SELECT 1");
  }

  /** One transaction. A deadlock is the database asking for a second try, so it gets one. */
  private async tx<T>(work: (c: PoolConnection) => Promise<T>): Promise<T> {
    for (let i = 0; ; i++) {
      const c = await this.pool.getConnection();
      try {
        await c.beginTransaction();
        const out = await work(c);
        await c.commit();
        return out;
      } catch (e) {
        await c.rollback().catch(() => {});
        const again = ["ER_LOCK_DEADLOCK", "ER_CHECKREAD"].includes((e as { code?: string }).code ?? "");
        if (e instanceof HttpException || !again || i >= 6) throw e;
        await new Promise((r) => setTimeout(r, 10 + Math.random() * 40));
      } finally {
        c.release();
      }
    }
  }

  /** The first request of a visitor makes the sample. A second one at the same moment waits on the key and finds it. */
  async enter(space: string) {
    const [seen] = await this.pool.execute<ResultSetHeader>("UPDATE spaces SET seen_at = CURRENT_TIMESTAMP(3) WHERE id = ?", [space]);
    if (seen.affectedRows) return;
    await this.tx(async (c) => {
      const [made] = await c.execute<ResultSetHeader>("INSERT IGNORE INTO spaces (id) VALUES (?)", [space]);
      if (made.affectedRows) await this.seed(c, space);
    });
    const [old] = await this.pool.query<Row[]>("SELECT id FROM spaces ORDER BY seen_at DESC LIMIT 50 OFFSET ?", [MAX_SPACES]);
    for (const o of old) await this.pool.execute("DELETE FROM spaces WHERE id = ?", [o.id]);
  }

  async reset(space: string) {
    await this.tx(async (c) => {
      await c.execute("DELETE FROM spaces WHERE id = ?", [space]);
      await c.execute("INSERT INTO spaces (id) VALUES (?)", [space]);
      await this.seed(c, space);
    });
  }

  private async seed(c: PoolConnection, space: string) {
    for (const v of sampleVisits) {
      await c.execute("INSERT INTO visits VALUES (?,?,?,?,?,?,?)", [space, v.id, v.unit, v.patient, v.room, v.from, v.to]);
    }
    for (const p of sampleCaregivers) await this.putCaregiver(c, space, p);
    const { comment, ...visit } = sampleVisits[0];
    const answer = proposeByRules(comment, visit, sampleCaregivers);
    await this.write(c, space, randomUUID(), visit, comment, answer, "Plain rules, no model", (await this.roster(space, c)).people);
  }

  private async putCaregiver(c: PoolConnection, space: string, p: Caregiver) {
    await c.execute("INSERT INTO caregivers VALUES (?,?,?,?,?)", [space, p.id, p.name, p.goesBy, p.role]);
    for (const s of p.shifts) await c.execute("INSERT INTO shifts VALUES (?,?,?,?)", [space, s.visit, p.id, s.shift]);
  }

  async roster(space: string, on: Pool | PoolConnection = this.pool): Promise<{ visits: Visit[]; people: Caregiver[] }> {
    const [v] = await on.execute<Row[]>("SELECT id, unit, patient, room, from_day, to_day FROM visits WHERE space = ? ORDER BY id", [space]);
    const [p] = await on.execute<Row[]>("SELECT id, name, goes_by, role FROM caregivers WHERE space = ? ORDER BY name", [space]);
    const [s] = await on.execute<Row[]>("SELECT caregiver_id, visit_id, shift FROM shifts WHERE space = ? ORDER BY visit_id, shift", [space]);
    return {
      visits: v.map((x) => ({ id: x.id, unit: x.unit, patient: x.patient, room: x.room, from: x.from_day, to: x.to_day })),
      people: p.map((x) => ({
        id: x.id, name: x.name, goesBy: x.goes_by, role: x.role,
        shifts: s.filter((y) => y.caregiver_id === x.id).map((y) => ({ visit: y.visit_id as string, shift: y.shift as Shift })),
      })),
    };
  }

  async visit(space: string, id: string) {
    const { visits, people } = await this.roster(space);
    const visit = visits.find((v) => v.id === id);
    if (!visit) throw new UnprocessableEntityException("Choose a stay from the list.");
    return { visit, people };
  }

  async already(space: string, key: string, visitId: string, text: string): Promise<number | null> {
    const [r] = await this.pool.execute<Row[]>("SELECT id, visit_id, body FROM comments WHERE space = ? AND client_key = ?", [space, key]);
    if (!r.length) return null;
    if (r[0].body !== text || r[0].visit_id !== visitId) throw new ConflictException("This key was used for another comment. Write a new comment.");
    return Number(r[0].id);
  }

  /** Save a comment with everything that follows from it, or nothing. */
  async save(space: string, key: string, visit: Visit, text: string, answer: Answer, source: string): Promise<{ commentId: number; repeated: boolean }> {
    try {
      return await this.tx(async (c) => {
        const [n] = await c.execute<Row[]>("SELECT COUNT(*) AS n FROM comments WHERE space = ?", [space]);
        if (n[0].n >= MAX_COMMENTS) throw new ConflictException(`This demo keeps ${MAX_COMMENTS} comments. Press Reset sample data to start again.`);
        const { people } = await this.roster(space, c);
        return { commentId: await this.write(c, space, key, visit, text, answer, source, people), repeated: false };
      });
    } catch (e) {
      if ((e as { code?: string }).code !== "ER_DUP_ENTRY") throw e;
      const id = await this.already(space, key, visit.id, text);
      if (id === null) throw e;
      return { commentId: id, repeated: true };
    }
  }

  private async write(c: PoolConnection, space: string, key: string, visit: Visit, text: string, answer: Answer, source: string, people: Caregiver[]) {
    const { pieces, rejected } = check(text, visit, people, answer);
    const [r] = await c.execute<ResultSetHeader>(
      "INSERT INTO comments (space, client_key, visit_id, body, source, answer, rejected) VALUES (?,?,?,?,?,?,?)",
      [space, key, visit.id, text, source, JSON.stringify({ pieces: answer }), JSON.stringify(rejected)]);
    for (const { route, caregiverIds, ...detail } of pieces) {
      const out = route === "send" || route === "private";
      const [p] = await c.execute<ResultSetHeader>("INSERT INTO pieces (space, comment_id, status, route, detail) VALUES (?,?,?,?,?)",
        [space, r.insertId, out ? "sent" : route === "none" ? "closed" : "open", route, JSON.stringify(detail)]);
      if (out) await this.give(c, space, visit.id, p.insertId, caregiverIds);
    }
    return r.insertId;
  }

  private async balance(c: PoolConnection, space: string, visitId: string, caregiverId: string) {
    await c.execute("SELECT id FROM caregivers WHERE space = ? AND id = ? FOR UPDATE", [space, caregiverId]);
    const [r] = await c.execute<Row[]>(
      "SELECT COALESCE(SUM(points), 0) AS points, COUNT(*) AS n FROM ledger WHERE space = ? AND visit_id = ? AND caregiver_id = ?", [space, visitId, caregiverId]);
    return { points: Number(r[0].points), next: Number(r[0].n) + 1 };
  }

  private async give(c: PoolConnection, space: string, visitId: string, pieceId: number, ids: string[]) {
    for (const id of [...ids].sort()) {
      await c.execute("INSERT INTO recipients (piece_id, space, caregiver_id) VALUES (?,?,?)", [pieceId, space, id]);
      const b = await this.balance(c, space, visitId, id);
      if (b.points === 0) await this.entry(c, space, visitId, id, b.next, POINTS, "Thanked by a patient");
    }
  }

  private entry(c: PoolConnection, space: string, visitId: string, id: string, no: number, points: number, why: string) {
    return c.execute("INSERT INTO ledger (space, visit_id, caregiver_id, entry_no, points, why) VALUES (?,?,?,?,?,?)", [space, visitId, id, no, points, why]);
  }

  private async lock(c: PoolConnection, space: string, id: number) {
    const [r] = await c.execute<Row[]>("SELECT id, comment_id, status, route, detail FROM pieces WHERE id = ? AND space = ? FOR UPDATE", [id, space]);
    if (!r.length) throw new NotFoundException("This part no longer exists. Load the page again.");
    const [k] = await c.execute<Row[]>("SELECT visit_id FROM comments WHERE id = ?", [r[0].comment_id]);
    return { status: r[0].status as string, route: r[0].route as string, detail: JSON.parse(r[0].detail) as Detail, visitId: k[0].visit_id as string };
  }

  async decide(space: string, id: number, d: Decision) {
    await this.tx(async (c) => {
      const p = await this.lock(c, space, id);
      if (p.status !== "open") throw new ConflictException("Somebody already decided this one.");
      const put = (status: string, route: string, why: string) =>
        c.execute("UPDATE pieces SET status = ?, route = ?, detail = ? WHERE id = ?",
          [status, route, JSON.stringify({ ...p.detail, reasons: [...p.detail.reasons, why] }), id]);
      if (d.action === "read") {
        if (p.route === "hold") throw new ConflictException("Choose where this part goes first.");
        await put("closed", p.route, "Read by a person.");
      } else if (p.route !== "hold") {
        throw new ConflictException(`A ${p.route === "safety" ? "safety report" : "complaint"} cannot be sent on as thanks. Mark it as read.`);
      } else if (d.action === "send") {
        const { people } = await this.roster(space, c);
        const ids = [...new Set(d.caregiverIds ?? [])];
        if (!ids.length) throw new UnprocessableEntityException("Choose who is thanked.");
        for (const x of ids) {
          const who = people.find((q) => q.id === x);
          if (!who?.shifts.some((s) => s.visit === p.visitId)) throw new UnprocessableEntityException(`${who?.name ?? "This person"} did not work there during this stay.`);
        }
        await put("sent", p.detail.private ? "private" : "send", "A person chose who is thanked.");
        await this.give(c, space, p.visitId, id, ids);
      } else if (d.action === "drop") {
        await put("closed", "none", "A person decided that nothing is passed on.");
      } else {
        await put("open", d.action, "Moved here by a person.");
      }
    });
  }

  async notMe(space: string, id: number, caregiverId: string) {
    await this.tx(async (c) => {
      const p = await this.lock(c, space, id);
      const [gone] = await c.execute<ResultSetHeader>("DELETE FROM recipients WHERE piece_id = ? AND caregiver_id = ?", [id, caregiverId]);
      if (!gone.affectedRows) throw new ConflictException("These thanks were already given back.");
      const b = await this.balance(c, space, p.visitId, caregiverId);
      const [more] = await c.execute<Row[]>(
        `SELECT 1 FROM recipients r JOIN pieces p ON p.id = r.piece_id JOIN comments k ON k.id = p.comment_id
          WHERE r.space = ? AND r.caregiver_id = ? AND k.visit_id = ? LIMIT 1`, [space, caregiverId, p.visitId]);
      if (!more.length && b.points > 0) await this.entry(c, space, p.visitId, caregiverId, b.next, -b.points, "Given back: it was not me");
      const { people } = await this.roster(space, c);
      const who = people.find((x) => x.id === caregiverId)?.name ?? "This person";
      const [left] = await c.execute<Row[]>("SELECT 1 FROM recipients WHERE piece_id = ? LIMIT 1", [id]);
      const detail = { ...p.detail, reasons: [...p.detail.reasons, `${who} says it was not them.`],
        candidates: p.detail.candidates.filter((x) => x !== caregiverId) };
      await c.execute("UPDATE pieces SET status = ?, route = ?, detail = ? WHERE id = ?",
        left.length ? [p.status, p.route, JSON.stringify(detail), id] : ["open", "hold", JSON.stringify(detail), id]);
    });
  }

  async addCaregiver(space: string, visitId: string, name: string, goesBy: string, role: string, shift: Shift) {
    await this.visit(space, visitId);
    await this.tx(async (c) => {
      const [n] = await c.execute<Row[]>("SELECT COUNT(*) AS n FROM caregivers WHERE space = ?", [space]);
      if (n[0].n >= 40) throw new ConflictException("This demo keeps 40 caregivers. Press Reset sample data to start again.");
      await this.putCaregiver(c, space, { id: randomUUID(), name, goesBy, role, shifts: [{ visit: visitId, shift }] });
    });
  }

  async comment(space: string, id: number) {
    const [r] = await this.pool.execute<Row[]>("SELECT visit_id, body FROM comments WHERE id = ? AND space = ?", [id, space]);
    if (!r.length) throw new NotFoundException("This comment no longer exists. Load the page again.");
    return { text: r[0].body as string, visitId: r[0].visit_id as string };
  }

  async state(space: string) {
    const { visits, people } = await this.roster(space);
    const q = async (sql: string) => (await this.pool.execute<Row[]>(sql, [space]))[0];
    const comments = await q("SELECT id, visit_id, body, source, answer, rejected FROM comments WHERE space = ? ORDER BY id DESC");
    const rows = await q("SELECT id, comment_id, status, route, detail FROM pieces WHERE space = ? ORDER BY id");
    const got = await q("SELECT piece_id, caregiver_id FROM recipients WHERE space = ? ORDER BY caregiver_id");
    const ledger = await q("SELECT caregiver_id, visit_id, points, why FROM ledger WHERE space = ? ORDER BY id");
    const pieces = rows.map((p) => ({
      ...(JSON.parse(p.detail) as Detail), id: Number(p.id), commentId: Number(p.comment_id), status: p.status as string, route: p.route as Piece["route"],
      caregiverIds: got.filter((g) => g.piece_id === p.id).map((g) => g.caregiver_id as string),
      visitId: comments.find((k) => k.id === p.comment_id)?.visit_id as string,
    }));
    const open = (route: string) => pieces.filter((p) => p.status === "open" && p.route === route);
    return {
      visits, people,
      comments: comments.map((k) => ({ id: Number(k.id), visitId: k.visit_id as string, text: k.body as string, source: k.source as string,
        answer: JSON.stringify(JSON.parse(k.answer), null, 2), rejected: JSON.parse(k.rejected), pieces: pieces.filter((p) => p.commentId === Number(k.id)) })),
      held: open("hold"), safety: open("safety"), manager: open("manager"),
      board: {
        items: pieces.filter((p) => p.status === "sent").reverse(),
        people: people.map((c) => ({
          id: c.id, name: c.name, role: c.role,
          points: ledger.filter((l) => l.caregiver_id === c.id).reduce((n, l) => n + l.points, 0),
          thanks: got.filter((g) => g.caregiver_id === c.id).length,
        })).sort((a, b) => b.points - a.points || a.name.localeCompare(b.name)),
      },
      ledger: ledger.map((l) => ({ caregiverId: l.caregiver_id as string, visitId: l.visit_id as string, points: l.points as number, why: l.why as string })),
    };
  }
}

export type State = Awaited<ReturnType<Store["state"]>> & { model: boolean };
