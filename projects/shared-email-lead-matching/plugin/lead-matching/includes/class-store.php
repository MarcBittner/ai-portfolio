<?php

namespace LeadMatching;

/**
 * The plugin's own table. One row holds the request and its sending job, written in one statement,
 * so there is never a request without a job or a job without a request. Rows are never deleted here.
 */
final class Store
{
    private const LEASE = 120;

    private $clock;

    public function __construct(private Db $db, private string $table, ?callable $clock = null)
    {
        $this->clock = $clock ?? 'time';
    }

    public static function sqliteSchema(string $table): string
    {
        $text = implode(', ', array_map(fn ($c) => "$c TEXT NOT NULL DEFAULT ''", PressIdentity::FIELDS));
        return "CREATE TABLE $table (id INTEGER PRIMARY KEY AUTOINCREMENT, submission_id TEXT UNIQUE NOT NULL, content_hash TEXT,
            created_at TEXT, $text, status TEXT, attempts INTEGER DEFAULT 0, next_try_at INTEGER DEFAULT 0,
            locked_until INTEGER DEFAULT 0, lock_token TEXT DEFAULT '', last_error TEXT DEFAULT '', refused_field TEXT DEFAULT '',
            entry_key TEXT, verdict TEXT DEFAULT '', maybe_keys TEXT DEFAULT '', why TEXT DEFAULT '');
            CREATE TABLE {$table}_lock (name TEXT PRIMARY KEY, locked_until INTEGER)";
    }

    private function now(): int
    {
        return (int) ($this->clock)();
    }

    /** @return string "new", "repeat" or "conflict" (PressIdentity) */
    public function add(string $id, array $fields, ?string $createdAt = null): string
    {
        $row = ['submission_id' => strtolower($id), 'content_hash' => PressIdentity::hash($fields),
            'created_at' => $createdAt ?? gmdate('Y-m-d H:i:s', $this->now()), 'status' => 'queued'];
        foreach (PressIdentity::FIELDS as $name) {
            $row[$name] = (string) ($fields[$name] ?? '');
        }
        if ($this->db->insert($this->table, $row)) {
            return 'new';
        }
        $old = $this->db->all("SELECT content_hash FROM {$this->table} WHERE submission_id = ?", [$row['submission_id']]);
        if (!$old) {
            throw new \RuntimeException('the request could not be stored');
        }
        return PressIdentity::decide($old[0]['content_hash'], $row['content_hash']);
    }

    public function all(): array
    {
        return $this->db->all("SELECT * FROM {$this->table} ORDER BY id");
    }

    public function waiting(): int
    {
        return (int) $this->db->all("SELECT COUNT(*) AS n FROM {$this->table} WHERE status IN ('queued', 'sending')")[0]['n'];
    }

    /** Only one worker at a time may decide who is who, or hand out a row. */
    public function locked(callable $work)
    {
        $lock = $this->table . '_lock';
        if (!$this->db->all("SELECT name FROM $lock WHERE name = ?", ['worker'])) {
            $this->db->insert($lock, ['name' => 'worker', 'locked_until' => 0]);
        }
        for ($try = 0; $try < 200; $try++) {
            if ($this->db->run("UPDATE $lock SET locked_until = ? WHERE name = ? AND locked_until < ?", [$this->now() + 30, 'worker', $this->now()])) {
                try {
                    return $work();
                } finally {
                    $this->db->run("UPDATE $lock SET locked_until = 0 WHERE name = ?", ['worker']);
                }
            }
            usleep(25_000);
        }
        return null;
    }

    public function undecided(): array
    {
        return $this->db->all("SELECT * FROM {$this->table} WHERE entry_key IS NULL ORDER BY id");
    }

    /** @return array<string,array> entry key => its rows, oldest first */
    public function entries(): array
    {
        $out = [];
        foreach ($this->db->all("SELECT * FROM {$this->table} WHERE entry_key IS NOT NULL ORDER BY id") as $row) {
            $out[$row['entry_key']][] = $row;
        }
        return $out;
    }

    public function entry(string $key): array
    {
        return $this->db->all("SELECT * FROM {$this->table} WHERE entry_key = ? ORDER BY id", [$key]);
    }

    public function decided(int $id, string $key, string $verdict, array $maybe, string $why): void
    {
        $this->db->run(
            "UPDATE {$this->table} SET entry_key = ?, verdict = ?, maybe_keys = ?, why = ? WHERE id = ? AND entry_key IS NULL",
            [$key, $verdict, implode(',', $maybe), $why, $id]
        );
    }

    /** The oldest row that is due, or one whose worker went silent. A row already taken is not handed out again. */
    public function claim(): ?array
    {
        return $this->locked(function () {
            $now = $this->now();
            $free = "entry_key IS NOT NULL AND ((status = 'queued' AND next_try_at <= ?) OR (status = 'sending' AND locked_until < ?))";
            foreach ($this->db->all("SELECT * FROM {$this->table} WHERE $free ORDER BY id LIMIT 20", [$now, $now]) as $row) {
                $busy = $this->db->all(
                    "SELECT id FROM {$this->table} WHERE entry_key = ? AND id <> ? AND status = 'sending' AND locked_until >= ?",
                    [$row['entry_key'], (int) $row['id'], $now]
                );
                if ($busy) {
                    continue;
                }
                $token = bin2hex(random_bytes(8));
                $taken = $this->db->run(
                    "UPDATE {$this->table} SET status = 'sending', attempts = attempts + 1, lock_token = ?, locked_until = ? WHERE id = ? AND $free",
                    [$token, $now + self::LEASE, (int) $row['id'], $now, $now]
                );
                if ($taken === 1) {
                    return ['lock_token' => $token, 'attempts' => $row['attempts'] + 1] + $row;
                }
            }
            return null;
        });
    }

    private function note(array $row, string $status, int $nextTry, string $error, string $field): void
    {
        $this->db->run(
            "UPDATE {$this->table} SET status = ?, next_try_at = ?, last_error = ?, refused_field = ?, locked_until = 0
             WHERE id = ? AND lock_token = ?",
            [$status, $nextTry, substr($error, 0, 190), $field, (int) $row['id'], $row['lock_token']]
        );
    }

    public function sent(array $row): void
    {
        $this->note($row, 'sent', 0, '', '');
    }

    public function later(array $row, string $error): void
    {
        $wait = min(3600, 30 * 2 ** min(10, $row['attempts'] - 1));
        $this->note($row, 'queued', $this->now() + $wait, $error, '');
    }

    public function refused(array $row, string $error, string $field): void
    {
        $this->note($row, 'refused', 0, $error, $field);
    }
}
