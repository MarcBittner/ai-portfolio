<?php
declare(strict_types=1);

namespace Mpi;

final class Db
{
    private ?\PDO $pdo = null;

    public function __construct(private readonly string $dsn = '') {}

    public function pdo(): \PDO
    {
        if ($this->pdo === null) {
            $dsn = $this->dsn !== '' ? $this->dsn : 'sqlite:' . (getenv('MPI_DB') ?: sys_get_temp_dir() . '/mpi-calls.sqlite');
            $this->pdo = new \PDO($dsn, null, null, [\PDO::ATTR_ERRMODE => \PDO::ERRMODE_EXCEPTION, \PDO::ATTR_DEFAULT_FETCH_MODE => \PDO::FETCH_ASSOC]);
            $this->pdo->exec('CREATE TABLE IF NOT EXISTS calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ro_id TEXT NOT NULL, outcome TEXT NOT NULL, turns INTEGER NOT NULL,
                max_turn_ms INTEGER NOT NULL, total_ms INTEGER NOT NULL, approved_total REAL NOT NULL, over_budget INTEGER NOT NULL, created_at TEXT NOT NULL)');
            $this->pdo->exec('CREATE TABLE IF NOT EXISTS dms_writes (
                idem_key TEXT PRIMARY KEY, ro_id TEXT NOT NULL, approved TEXT NOT NULL, declined TEXT NOT NULL, created_at TEXT NOT NULL)');
        }
        return $this->pdo;
    }

    public function recordCall(array $c): int
    {
        $this->pdo()->prepare('INSERT INTO calls (ro_id, outcome, turns, max_turn_ms, total_ms, approved_total, over_budget, created_at) VALUES (?,?,?,?,?,?,?,?)')
            ->execute([$c['ro_id'], $c['outcome'], $c['turns'], $c['max_turn_ms'], $c['total_ms'], $c['approved_total'], $c['over_budget'] ? 1 : 0, gmdate('c')]);
        return (int) $this->pdo()->lastInsertId();
    }

    public function metrics(): array
    {
        $rows = $this->pdo()->query('SELECT max_turn_ms FROM calls ORDER BY max_turn_ms')->fetchAll(\PDO::FETCH_COLUMN);
        $n = count($rows);
        $pct = static fn (float $p): ?int => $n === 0 ? null : (int) $rows[(int) min($n - 1, max(0, ceil($p * $n) - 1))];
        return [
            'calls' => $n,
            'turn_latency_p50_ms' => $pct(0.5),
            'turn_latency_p95_ms' => $pct(0.95),
            'by_outcome' => $this->pdo()->query('SELECT outcome, COUNT(*) AS calls, ROUND(SUM(approved_total),2) AS approved_total FROM calls GROUP BY outcome ORDER BY calls DESC')->fetchAll(),
            'over_latency_budget' => (int) $this->pdo()->query('SELECT COALESCE(SUM(over_budget),0) FROM calls')->fetchColumn(),
            'recent' => $this->pdo()->query('SELECT id, ro_id, outcome, turns, max_turn_ms, approved_total, created_at FROM calls ORDER BY id DESC LIMIT 8')->fetchAll(),
        ];
    }
}
