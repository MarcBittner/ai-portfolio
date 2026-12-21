<?php
declare(strict_types=1);

namespace Mpi;

/** Stand-in for a dealership management system API: write-backs are idempotent on the key, and the first attempt can fail with a 503. */
final class Dms
{
    public function __construct(private readonly Db $db) {}

    public function writeBack(string $roId, array $approved, array $declined, string $key, bool $flaky): array
    {
        $attempts = [];
        $existing = $this->db->pdo()->prepare('SELECT status FROM dms_writes WHERE idem_key = ?');
        $existing->execute([$key]);
        if ($existing->fetchColumn() !== false) {
            return ['status' => 'duplicate_ignored', 'attempts' => [['n' => 1, 'http' => 200, 'note' => 'idempotency key already applied']]];
        }
        $max = 3;
        for ($n = 1; $n <= $max; $n++) {
            $fail = $flaky && $n === 1;
            $attempts[] = ['n' => $n, 'http' => $fail ? 503 : 201, 'wait_ms' => $fail ? 0 : ($n > 1 ? 250 * (2 ** ($n - 2)) : 0)];
            if (!$fail) {
                $this->db->pdo()->prepare('INSERT INTO dms_writes (idem_key, ro_id, approved, declined, created_at) VALUES (?,?,?,?,?)')
                    ->execute([$key, $roId, implode(',', $approved), implode(',', $declined), gmdate('c')]);
                return ['status' => 'applied', 'attempts' => $attempts];
            }
        }
        return ['status' => 'failed', 'attempts' => $attempts];
    }
}
