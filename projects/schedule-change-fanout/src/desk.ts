import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

const schema = readFileSync(new URL("./schema.sql", import.meta.url), "utf8");

export const CHANNELS = ["push", "email", "sms"] as const;
export type Channel = (typeof CHANNELS)[number];
export const CONSUMERS = ["calendar-feed", "field-conflicts", "notify-push", "notify-email", "notify-sms"] as const;
export type Consumer = (typeof CONSUMERS)[number];
export const MAX_ATTEMPTS = 4;
const MAX_EVENTS = 200;

export const FIELDS = ["Riverside 1", "Riverside 2", "North Park", "Elm Street"];
export const KICKOFFS = ["Sat 09:00", "Sat 11:00", "Sat 13:00", "Sat 15:00", "Sun 10:00", "Sun 14:00"];

const TEAMS = ["U8 Sparks", "U8 Otters", "U9 Kites", "U9 Lynx", "U11 Hawks", "U11 Terns", "U10 Falcons", "U10 Comets", "U12 Rapids", "U12 Owls", "U14 Harbor", "U14 Summit", "U16 Forge", "U16 Meridian", "U18 Peak", "U18 Delta"];
const FIRST = ["Ana", "Ben", "Cal", "Dee", "Eli", "Fay", "Gus", "Hana", "Ivan", "Jo", "Kai", "Lena", "Mo", "Nia", "Omar", "Pia"];
const LAST = ["Reyes", "Okafor", "Lind", "Moreau", "Tanaka", "Ruiz", "Novak", "Haddad"];

export class Rejected extends Error {}

type EventRow = { seq: number; type: string; game_id: number; version: number; field: string; kickoff: string };

export class Desk {
  db = new DatabaseSync(":memory:");
  tick = 0;
  down = new Set<Channel>();
  duplicatesSuppressed = 0;

  constructor() {
    this.db.exec(schema);
    this.seed();
  }

  private all<T>(sql: string, ...args: (string | number)[]): T[] {
    return this.db.prepare(sql).all(...args) as T[];
  }

  private run(sql: string, ...args: (string | number)[]) {
    return this.db.prepare(sql).run(...args);
  }

  private tx<T>(fn: () => T): T {
    this.db.exec("BEGIN");
    try {
      const out = fn();
      this.db.exec("COMMIT");
      return out;
    } catch (err) {
      this.db.exec("ROLLBACK");
      throw err;
    }
  }

  private seed() {
    this.tx(() => {
      TEAMS.forEach((name, t) => {
        this.run("INSERT INTO teams VALUES (?, ?)", t + 1, name);
        for (let m = 0; m < 15; m++) {
          this.run(
            "INSERT INTO members (team_id, name, role, channel) VALUES (?, ?, ?, ?)",
            t + 1,
            `${FIRST[(m + t * 3) % FIRST.length]} ${LAST[(m * 3 + t) % LAST.length]}`,
            m === 0 ? "coach" : "guardian",
            m % 5 === 4 ? "sms" : m % 3 === 2 ? "email" : "push",
          );
        }
      });
      for (let g = 0; g < TEAMS.length / 2; g++) {
        this.run(
          "INSERT INTO games (id, home_id, away_id, field, kickoff) VALUES (?, ?, ?, ?, ?)",
          g + 1, 2 * g + 1, 2 * g + 2, FIELDS[g % FIELDS.length], KICKOFFS[g < FIELDS.length ? 0 : 1],
        );
      }
      this.run("INSERT INTO calendar SELECT id, version, field, kickoff, status FROM games");
    });
  }

  // The schedule write and its event commit together, so a crash cannot leave one without the other.
  private change(gameId: number, type: "game.moved" | "game.cancelled", field?: string, kickoff?: string): number {
    const game = this.all<{ field: string; kickoff: string; status: string; version: number }>(
      "SELECT field, kickoff, status, version FROM games WHERE id = ?", gameId,
    )[0];
    if (!game) throw new Rejected("No such game.");
    if (game.status === "cancelled") throw new Rejected("That game is already cancelled.");
    const next = { field: field ?? game.field, kickoff: kickoff ?? game.kickoff, version: game.version + 1 };
    if (type === "game.moved" && next.field === game.field && next.kickoff === game.kickoff) {
      throw new Rejected("Pick a different field or time.");
    }
    if (this.all<{ n: number }>("SELECT count(*) AS n FROM events")[0].n >= MAX_EVENTS) {
      throw new Rejected("This session is full. Press Reset.");
    }
    this.run(
      "UPDATE games SET field = ?, kickoff = ?, status = ?, version = ? WHERE id = ?",
      next.field, next.kickoff, type === "game.cancelled" ? "cancelled" : "scheduled", next.version, gameId,
    );
    const seq = Number(
      this.run(
        "INSERT INTO events (type, game_id, version, field, kickoff) VALUES (?, ?, ?, ?, ?)",
        type, gameId, next.version, next.field, next.kickoff,
      ).lastInsertRowid,
    );
    this.run("INSERT INTO outbox (event_seq) VALUES (?)", seq);
    return seq;
  }

  move(gameId: number, field: string, kickoff: string): number {
    if (!FIELDS.includes(field) || !KICKOFFS.includes(kickoff)) throw new Rejected("Unknown field or time.");
    return this.tx(() => this.change(gameId, "game.moved", field, kickoff));
  }

  cancel(gameId: number): number {
    return this.tx(() => this.change(gameId, "game.cancelled"));
  }

  rainout(field: string): number[] {
    return this.tx(() => {
      const ids = this.all<{ id: number }>("SELECT id FROM games WHERE (field = ? OR ? = '*') AND status <> 'cancelled' ORDER BY id", field, field);
      if (!ids.length) throw new Rejected("No scheduled games on that field.");
      return ids.map((g) => this.change(g.id, "game.cancelled"));
    });
  }

  private relay() {
    this.tx(() => {
      for (const row of this.all<{ event_seq: number }>("SELECT event_seq FROM outbox WHERE published = 0 ORDER BY event_seq")) {
        for (const consumer of CONSUMERS) {
          this.run("INSERT OR IGNORE INTO deliveries (consumer, event_seq, due_tick) VALUES (?, ?, ?)", consumer, row.event_seq, this.tick);
        }
        this.run("UPDATE outbox SET published = 1 WHERE event_seq = ?", row.event_seq);
      }
    });
  }

  private handle(consumer: Consumer, ev: EventRow): string {
    if (consumer === "calendar-feed") {
      const res = this.run(
        "UPDATE calendar SET version = ?, field = ?, kickoff = ?, status = ? WHERE game_id = ? AND version < ?",
        ev.version, ev.field, ev.kickoff, ev.type === "game.cancelled" ? "cancelled" : "scheduled", ev.game_id, ev.version,
      );
      return res.changes ? "feed updated" : "feed already newer";
    }
    if (consumer === "field-conflicts") {
      this.run("DELETE FROM conflicts");
      this.run("DELETE FROM conflicts");
      this.run(
        `INSERT INTO conflicts SELECT g.field, g.kickoff, group_concat(h.name || ' v ' || w.name, ' and ')
         FROM games g JOIN teams h ON h.id = g.home_id JOIN teams w ON w.id = g.away_id
         WHERE g.status = 'scheduled' GROUP BY g.field, g.kickoff HAVING count(*) > 1`,
      );
      return "conflicts recomputed";
    }
    const channel = consumer.slice("notify-".length) as Channel;
    const newer = this.all<{ version: number }>("SELECT version FROM games WHERE id = ?", ev.game_id)[0].version;
    if (newer > ev.version) return "superseded by a later change, not sent";
    if (this.down.has(channel)) throw new Error(`${channel} provider unavailable`);
    const match = this.all<{ name: string }>(
      "SELECT h.name || ' v ' || w.name AS name FROM games g JOIN teams h ON h.id = g.home_id JOIN teams w ON w.id = g.away_id WHERE g.id = ?",
      ev.game_id,
    )[0].name;
    const body = ev.type === "game.cancelled"
      ? `${match}: the ${ev.kickoff} game at ${ev.field} is cancelled.`
      : `${match}: moved to ${ev.kickoff} at ${ev.field}.`;
    const recipients = this.all<{ id: number }>(
      "SELECT mb.id FROM members mb JOIN games g ON mb.team_id IN (g.home_id, g.away_id) WHERE g.id = ? AND mb.channel = ?",
      ev.game_id, channel,
    );
    let sent = 0;
    for (const r of recipients) {
      sent += Number(this.run("INSERT OR IGNORE INTO messages (event_seq, member_id, body) VALUES (?, ?, ?)", ev.seq, r.id, body).changes);
    }
    this.duplicatesSuppressed += recipients.length - sent;
    return `${sent} sent, ${recipients.length - sent} already had it`;
  }

  // One pass of every consumer. The clock jumps to the next due retry so backoff never needs a real wait.
  work(): { processed: number; ms: number } {
    const started = performance.now();
    this.relay();
    const next = this.all<{ t: number | null }>("SELECT min(due_tick) AS t FROM deliveries WHERE status = 'pending'")[0].t;
    if (next === null) return { processed: 0, ms: 0 };
    this.tick = Math.max(this.tick, next);
    const due = this.all<{ consumer: Consumer; event_seq: number; attempts: number }>(
      "SELECT consumer, event_seq, attempts FROM deliveries WHERE status = 'pending' AND due_tick <= ? ORDER BY event_seq, consumer",
      this.tick,
    );
    for (const d of due) {
      const ev = this.all<EventRow>("SELECT * FROM events WHERE seq = ?", d.event_seq)[0];
      const attempts = d.attempts + 1;
      try {
        this.tx(() => {
          const note = this.handle(d.consumer, ev);
          this.run("UPDATE deliveries SET status = 'done', attempts = ?, note = ? WHERE consumer = ? AND event_seq = ?", attempts, note, d.consumer, d.event_seq);
        });
      } catch (err) {
        const dead = attempts >= MAX_ATTEMPTS;
        this.run(
          "UPDATE deliveries SET status = ?, attempts = ?, due_tick = ?, note = ? WHERE consumer = ? AND event_seq = ?",
          dead ? "dead" : "pending", attempts, this.tick + 2 ** (attempts - 1), (err as Error).message, d.consumer, d.event_seq,
        );
      }
    }
    this.tick += 1;
    return { processed: due.length, ms: Math.round((performance.now() - started) * 10) / 10 };
  }

  setProvider(channel: Channel, up: boolean) {
    if (!CHANNELS.includes(channel)) throw new Rejected("Unknown channel.");
    if (up) this.down.delete(channel);
    else this.down.add(channel);
  }

  // What an at-least-once queue does after a lost acknowledgement.
  redeliver(): number {
    const res = this.run("UPDATE deliveries SET status = 'pending', due_tick = ? WHERE status = 'done'", this.tick);
    if (!res.changes) throw new Rejected("Nothing delivered yet. Change a game and run the workers.");
    return Number(res.changes);
  }

  replayDead(): number {
    const res = this.run("UPDATE deliveries SET status = 'pending', attempts = 0, due_tick = ? WHERE status = 'dead'", this.tick);
    if (!res.changes) throw new Rejected("The dead-letter queue is empty.");
    return Number(res.changes);
  }

  state() {
    return {
      fields: FIELDS,
      kickoffs: KICKOFFS,
      down: [...this.down],
      games: this.all(
        `SELECT g.id, h.name || ' v ' || w.name AS match, g.field, g.kickoff, g.status,
                c.field AS feed_field, c.kickoff AS feed_kickoff, c.status AS feed_status
         FROM games g JOIN teams h ON h.id = g.home_id JOIN teams w ON w.id = g.away_id JOIN calendar c ON c.game_id = g.id ORDER BY g.id`,
      ),
      deliveries: this.all(
        `SELECT d.event_seq, e.type, h.name || ' v ' || w.name AS match, d.consumer, d.status, d.attempts, d.note
         FROM deliveries d JOIN events e ON e.seq = d.event_seq JOIN games g ON g.id = e.game_id
         JOIN teams h ON h.id = g.home_id JOIN teams w ON w.id = g.away_id
         ORDER BY d.event_seq DESC, d.consumer LIMIT 30`,
      ),
      messages: this.all(
        `SELECT m.event_seq, mb.name, mb.role, mb.channel, m.body FROM messages m JOIN members mb ON mb.id = m.member_id
         ORDER BY m.id DESC LIMIT 12`,
      ),
      conflicts: this.all("SELECT * FROM conflicts ORDER BY field, kickoff"),
      totals: {
        ...this.all<{ events: number; unpublished: number; messages: number; pending: number; dead: number }>(
          `SELECT (SELECT count(*) FROM events) AS events,
                  (SELECT count(*) FROM outbox WHERE published = 0) AS unpublished,
                  (SELECT count(*) FROM messages) AS messages,
                  (SELECT count(*) FROM deliveries WHERE status = 'pending') AS pending,
                  (SELECT count(*) FROM deliveries WHERE status = 'dead') AS dead`,
        )[0],
        duplicatesSuppressed: this.duplicatesSuppressed,
      },
    };
  }
}
