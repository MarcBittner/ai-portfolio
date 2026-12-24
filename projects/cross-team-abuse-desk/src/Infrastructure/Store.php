<?php

declare(strict_types=1);

namespace Abuse\Infrastructure;

/** Every decision is a new row; the current state is the latest row for a campaign and kind. */
final class Store
{
    private const KEEP = 200;

    private ?\PDO $db = null;

    public function __construct(private readonly string $path) {}

    private function db(): \PDO
    {
        if (null === $this->db) {
            $this->db = new \PDO('sqlite:'.($this->path ?: \dirname(__DIR__, 2).'/var/desk.sqlite'));
            $this->db->setAttribute(\PDO::ATTR_ERRMODE, \PDO::ERRMODE_EXCEPTION);
            $this->db->setAttribute(\PDO::ATTR_DEFAULT_FETCH_MODE, \PDO::FETCH_ASSOC);
            $this->db->exec('PRAGMA busy_timeout = 5000');
            $this->db->exec('CREATE TABLE IF NOT EXISTS decisions (id INTEGER PRIMARY KEY, campaign TEXT, kind TEXT, value TEXT, reason TEXT, at TEXT)');
        }

        return $this->db;
    }

    public function add(string $campaign, string $kind, string $value, string $reason): void
    {
        $this->db()->prepare('INSERT INTO decisions (campaign, kind, value, reason, at) VALUES (?, ?, ?, ?, ?)')
            ->execute([$campaign, $kind, $value, $reason, gmdate('Y-m-d H:i')]);
        // A public demo: visitors must not be able to grow the file without end.
        $this->db()->exec('DELETE FROM decisions WHERE id <= (SELECT MAX(id) FROM decisions) - '.self::KEEP);
    }

    /** @return list<array{campaign: string, kind: string, value: string, reason: string, at: string}> */
    public function all(): array
    {
        $query = $this->db()->query('SELECT campaign, kind, value, reason, at FROM decisions ORDER BY id');

        return false === $query ? [] : $query->fetchAll();
    }

    public function reset(): void
    {
        $this->db()->exec('DELETE FROM decisions');
    }
}
