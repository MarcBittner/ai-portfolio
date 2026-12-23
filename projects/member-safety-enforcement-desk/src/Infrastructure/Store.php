<?php

declare(strict_types=1);

namespace Safety\Infrastructure;

/** SQLite tables plus an append-only event log in which each row hashes the one before it. */
final class Store
{
    private ?\PDO $db = null;

    public function __construct(private readonly string $path) {}

    public function db(): \PDO
    {
        if (null === $this->db) {
            $this->db = new \PDO('sqlite:'.($this->path ?: \dirname(__DIR__, 2).'/var/desk.sqlite'));
            $this->db->setAttribute(\PDO::ATTR_ERRMODE, \PDO::ERRMODE_EXCEPTION);
            $this->db->setAttribute(\PDO::ATTR_DEFAULT_FETCH_MODE, \PDO::FETCH_ASSOC);
            $this->db->exec('PRAGMA busy_timeout = 5000');
        }

        return $this->db;
    }

    /**
     * Runs $work while holding the write lock, so two moderators cannot both decide one case.
     *
     * @template T
     * @param callable(): T $work
     * @return T
     */
    public function write(callable $work): mixed
    {
        $this->db()->exec('BEGIN IMMEDIATE');
        try {
            $result = $work();
            $this->db()->exec('COMMIT');

            return $result;
        } catch (\Throwable $e) {
            $this->db()->exec('ROLLBACK');
            throw $e;
        }
    }

    public function run(string $sql, array $args = []): \PDOStatement
    {
        $st = $this->db()->prepare($sql);
        $st->execute($args);

        return $st;
    }

    public function all(string $sql, array $args = []): array
    {
        return $this->run($sql, $args)->fetchAll();
    }

    public function one(string $sql, array $args = []): ?array
    {
        return $this->run($sql, $args)->fetch() ?: null;
    }

    public function log(string $actor, string $event, string $subject, string $detail): void
    {
        $prev = $this->one('SELECT hash FROM events ORDER BY id DESC LIMIT 1')['hash'] ?? '';
        $at = gmdate('Y-m-d\TH:i:s\Z');
        $this->run('INSERT INTO events (at, actor, event, subject, detail, hash) VALUES (?,?,?,?,?,?)',
            [$at, $actor, $event, $subject, $detail, self::hash($prev, $at, $actor, $event, $subject, $detail)]);
    }

    public function chainIntact(): bool
    {
        $prev = '';
        foreach ($this->all('SELECT * FROM events ORDER BY id') as $e) {
            if (self::hash($prev, $e['at'], $e['actor'], $e['event'], $e['subject'], $e['detail']) !== $e['hash']) {
                return false;
            }
            $prev = $e['hash'];
        }

        return true;
    }

    private static function hash(string ...$parts): string
    {
        return hash('sha256', json_encode($parts, \JSON_THROW_ON_ERROR));
    }
}
