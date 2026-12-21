import { DatabaseSync } from "node:sqlite";

export const MIGRATIONS = [
  {
    version: 1,
    up: `CREATE TABLE accounts (id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('user','house')));
CREATE TABLE transfers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  idem_key TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL,
  memo TEXT NOT NULL DEFAULT '',
  fingerprint TEXT NOT NULL,
  reverses INTEGER UNIQUE REFERENCES transfers(id)
);
CREATE TABLE entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  transfer_id INTEGER NOT NULL REFERENCES transfers(id),
  account_id TEXT NOT NULL REFERENCES accounts(id),
  cents INTEGER NOT NULL CHECK (cents <> 0)
);
CREATE INDEX entries_account ON entries(account_id);`,
    down: `DROP TABLE entries; DROP TABLE transfers; DROP TABLE accounts;`,
  },
  {
    version: 2,
    up: `ALTER TABLE transfers ADD COLUMN contest_id TEXT;
CREATE INDEX transfers_contest ON transfers(contest_id);`,
    down: `DROP INDEX transfers_contest; ALTER TABLE transfers DROP COLUMN contest_id;`,
  },
];

export class LedgerError extends Error {
  constructor(code, message, status = 422) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

export class Ledger {
  constructor(path = ":memory:") {
    this.db = new DatabaseSync(path);
    this.db.exec("PRAGMA foreign_keys = ON");
    this.db.exec("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)");
    if (!this.db.prepare("SELECT 1 FROM schema_version").get()) this.db.exec("INSERT INTO schema_version VALUES (0)");
    this.migrateTo(MIGRATIONS.length);
  }

  get version() {
    return this.db.prepare("SELECT version FROM schema_version").get().version;
  }

  tx(fn) {
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const out = fn();
      this.db.exec("COMMIT");
      return out;
    } catch (e) {
      this.db.exec("ROLLBACK");
      throw e;
    }
  }

  migrateTo(target) {
    if (target < 0 || target > MIGRATIONS.length) throw new LedgerError("bad_version", "unknown schema version", 400);
    while (this.version < target) {
      const m = MIGRATIONS[this.version];
      this.tx(() => {
        this.db.exec(m.up);
        this.db.prepare("UPDATE schema_version SET version = ?").run(m.version);
      });
    }
    while (this.version > target) {
      const m = MIGRATIONS[this.version - 1];
      this.tx(() => {
        this.db.exec(m.down);
        this.db.prepare("UPDATE schema_version SET version = ?").run(m.version - 1);
      });
    }
    return this.version;
  }

  openAccount(id, kind = "user") {
    if (!/^[a-z0-9_-]{1,32}$/.test(id)) throw new LedgerError("bad_account", "account id must be 1-32 chars of a-z 0-9 _ -", 400);
    this.db.prepare("INSERT OR IGNORE INTO accounts (id, kind) VALUES (?, ?)").run(id, kind);
  }

  account(id) {
    const a = this.db.prepare("SELECT id, kind FROM accounts WHERE id = ?").get(id);
    if (!a) throw new LedgerError("no_account", `no account ${id}`, 404);
    return a;
  }

  balance(id) {
    return this.db.prepare("SELECT COALESCE(SUM(cents), 0) AS b FROM entries WHERE account_id = ?").get(id).b;
  }

  /** One transfer = one balanced set of entries, written in one transaction. */
  post({ idemKey, kind, memo = "", legs, reverses = null, contestId = null }) {
    if (!idemKey || typeof idemKey !== "string") throw new LedgerError("no_key", "idempotency key required", 400);
    const sum = legs.reduce((s, l) => s + l.cents, 0);
    if (sum !== 0 || legs.some((l) => !Number.isSafeInteger(l.cents) || l.cents === 0))
      throw new LedgerError("unbalanced", "entries must be whole non-zero cents that sum to zero", 400);
    const fingerprint = JSON.stringify({ kind, legs, reverses, contestId });
    return this.tx(() => {
      const prior = this.db.prepare("SELECT id, fingerprint FROM transfers WHERE idem_key = ?").get(idemKey);
      if (prior) {
        if (prior.fingerprint !== fingerprint) throw new LedgerError("key_reuse", "idempotency key was used for a different request", 409);
        return { ...this.describe(prior.id), replayed: true };
      }
      for (const l of legs) {
        const acct = this.account(l.account);
        if (acct.kind === "user" && l.cents < 0 && this.balance(l.account) + l.cents < 0)
          throw new LedgerError("insufficient_funds", `${l.account} has ${this.balance(l.account)} cents, needs ${-l.cents}`);
      }
      const info =
        this.version >= 2
          ? this.db
              .prepare("INSERT INTO transfers (idem_key, kind, memo, fingerprint, reverses, contest_id) VALUES (?, ?, ?, ?, ?, ?)")
              .run(idemKey, kind, memo, fingerprint, reverses, contestId)
          : this.db.prepare("INSERT INTO transfers (idem_key, kind, memo, fingerprint, reverses) VALUES (?, ?, ?, ?, ?)").run(idemKey, kind, memo, fingerprint, reverses);
      const id = Number(info.lastInsertRowid);
      const ins = this.db.prepare("INSERT INTO entries (transfer_id, account_id, cents) VALUES (?, ?, ?)");
      for (const l of legs) ins.run(id, l.account, l.cents);
      return { ...this.describe(id), replayed: false };
    });
  }

  describe(id) {
    const t = this.db.prepare(`SELECT id, kind, memo, reverses${this.version >= 2 ? ", contest_id" : ""} FROM transfers WHERE id = ?`).get(id);
    const legs = this.db.prepare("SELECT account_id AS account, cents FROM entries WHERE transfer_id = ? ORDER BY id").all(id);
    return { id: t.id, kind: t.kind, memo: t.memo, reverses: t.reverses, contestId: t.contest_id ?? null, legs };
  }

  deposit(idemKey, account, cents) {
    this.openAccount(account);
    this.openAccount("house", "house");
    return this.post({ idemKey, kind: "deposit", legs: [{ account: "house", cents: -cents }, { account, cents }] });
  }

  withdraw(idemKey, account, cents) {
    return this.post({ idemKey, kind: "withdrawal", legs: [{ account, cents: -cents }, { account: "house", cents }] });
  }

  transfer(idemKey, from, to, cents, memo = "") {
    if (from === to) throw new LedgerError("same_account", "cannot transfer to the same account", 400);
    this.openAccount(to);
    return this.post({ idemKey, kind: "transfer", memo, legs: [{ account: from, cents: -cents }, { account: to, cents }] });
  }

  /** A reversal is a new transfer with opposite legs; history is never edited. */
  reverse(idemKey, transferId) {
    const t = this.db.prepare("SELECT id, kind FROM transfers WHERE id = ?").get(transferId);
    if (!t) throw new LedgerError("no_transfer", `no transfer ${transferId}`, 404);
    if (this.db.prepare("SELECT 1 FROM transfers WHERE reverses = ?").get(transferId)) {
      const again = this.db.prepare("SELECT idem_key FROM transfers WHERE reverses = ?").get(transferId);
      if (again.idem_key !== idemKey) throw new LedgerError("already_reversed", `transfer ${transferId} is already reversed`, 409);
    }
    if (t.kind === "reversal") throw new LedgerError("not_reversible", "a reversal cannot be reversed", 409);
    const legs = this.describe(transferId).legs.map((l) => ({ account: l.account, cents: -l.cents }));
    return this.post({ idemKey, kind: "reversal", memo: `reverses #${transferId}`, legs, reverses: transferId });
  }

  accounts() {
    return this.db
      .prepare("SELECT a.id, a.kind, COALESCE(SUM(e.cents), 0) AS balance FROM accounts a LEFT JOIN entries e ON e.account_id = a.id GROUP BY a.id ORDER BY a.kind DESC, a.id")
      .all();
  }

  history(limit = 25) {
    const ids = this.db.prepare("SELECT id FROM transfers ORDER BY id DESC LIMIT ?").all(limit);
    return ids.map((r) => this.describe(r.id));
  }

  /** The books are right when every transfer nets to zero, the house mirrors the users, and no user is overdrawn. */
  reconcile() {
    const unbalanced = this.db
      .prepare("SELECT transfer_id AS id, SUM(cents) AS net FROM entries GROUP BY transfer_id HAVING net <> 0")
      .all();
    const overdrawn = this.accounts().filter((a) => a.kind === "user" && a.balance < 0);
    const total = this.db.prepare("SELECT COALESCE(SUM(cents), 0) AS s FROM entries").get().s;
    const users = this.accounts().filter((a) => a.kind === "user").reduce((s, a) => s + a.balance, 0);
    const house = this.accounts().filter((a) => a.kind === "house").reduce((s, a) => s + a.balance, 0);
    return { ok: unbalanced.length === 0 && overdrawn.length === 0 && total === 0 && users + house === 0, unbalanced, overdrawn, total, users, house, schemaVersion: this.version };
  }

  /** Test and demo hook: write a row that breaks the books, so reconcile has something to catch. */
  corrupt() {
    this.openAccount("house", "house");
    this.openAccount("ghost");
    this.tx(() => {
      const id = Number(this.db.prepare("INSERT INTO transfers (idem_key, kind, memo, fingerprint) VALUES (?, 'manual', 'bad hand edit', '')").run(`corrupt-${Date.now()}-${Math.random()}`).lastInsertRowid);
      this.db.prepare("INSERT INTO entries (transfer_id, account_id, cents) VALUES (?, 'ghost', 500)").run(id);
    });
  }
}
