<?php

namespace App\Services;

use Illuminate\Support\Facades\DB;

class Queue
{
    private const SQL = "SELECT c.id, c.external_ref, c.patient_ref, c.state, c.category, c.medication, c.received_at, p.name AS partner
        FROM cases c JOIN partners p ON p.id = c.partner_id
        WHERE c.status = 'waiting_review'
        ORDER BY c.received_at, c.id
        LIMIT 25";

    public function waiting(): array
    {
        return DB::select(self::SQL);
    }

    public function plan(): array
    {
        return [
            'sql' => preg_replace('/\s+/', ' ', self::SQL),
            'rows_in_table' => DB::table('cases')->count(),
            'with_index' => $this->explain(true),
            'index_scans_off' => $this->explain(false),
        ];
    }

    private function explain(bool $indexes): array
    {
        return DB::transaction(function () use ($indexes) {
            if (! $indexes) {
                foreach (['indexscan', 'indexonlyscan', 'bitmapscan'] as $kind) {
                    DB::statement("SET LOCAL enable_$kind = off");
                }
            }
            $json = DB::select('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '.self::SQL)[0]->{'QUERY PLAN'};
            $root = json_decode($json, true)[0];
            $scan = $this->casesScan($root['Plan']);
            if (! $indexes) {
                foreach (['indexscan', 'indexonlyscan', 'bitmapscan'] as $kind) {
                    DB::statement("SET LOCAL enable_$kind = on");
                }
            }

            return [
                'milliseconds' => round($root['Execution Time'], 3),
                'scan' => $scan['Node Type'] ?? null,
                'index' => $scan['Index Name'] ?? null,
                'pages_read' => ($root['Plan']['Shared Hit Blocks'] ?? 0) + ($root['Plan']['Shared Read Blocks'] ?? 0),
                'rows_thrown_away' => $scan['Rows Removed by Filter'] ?? 0,
            ];
        });
    }

    private function casesScan(array $node): ?array
    {
        if (($node['Relation Name'] ?? null) === 'cases') {
            return $node;
        }
        foreach ($node['Plans'] ?? [] as $child) {
            if ($found = $this->casesScan($child)) {
                return $found;
            }
        }

        return null;
    }
}
