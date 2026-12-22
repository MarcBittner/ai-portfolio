<?php

namespace App\Leads;

use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;

class Delivery
{
    public function report(CarbonImmutable $today): array
    {
        $rows = DB::select(<<<'SQL'
            SELECT s.id, s.sponsor, s.lead_goal, s.starts_on, s.ends_on, a.title, a.slug,
                   COALESCE(SUM(CASE WHEN l.status = 'synced' THEN 1 ELSE 0 END), 0) AS delivered,
                   COALESCE(SUM(CASE WHEN l.status = 'failed' THEN 1 ELSE 0 END), 0) AS stuck,
                   COALESCE(SUM(CASE WHEN l.status = 'pending' THEN 1 ELSE 0 END), 0) AS waiting,
                   COALESCE(SUM(CASE WHEN l.status = 'not_qualified' THEN 1 ELSE 0 END), 0) AS not_qualified
            FROM sponsorships s
            JOIN articles a ON a.id = s.article_id
            LEFT JOIN leads l ON l.sponsorship_id = s.id
            GROUP BY s.id, s.sponsor, s.lead_goal, s.starts_on, s.ends_on, a.title, a.slug
            ORDER BY s.ends_on, s.id
            SQL);

        return array_map(fn ($r) => $this->row((array) $r, $today), $rows);
    }

    private function row(array $r, CarbonImmutable $today): array
    {
        foreach (['lead_goal', 'delivered', 'stuck', 'waiting', 'not_qualified'] as $k) {
            $r[$k] = (int) $r[$k];
        }
        $start = CarbonImmutable::parse($r['starts_on']);
        $end = CarbonImmutable::parse($r['ends_on']);
        $length = max(1, (int) $start->diffInDays($end));
        $elapsed = min($length, max(0, (int) $start->diffInDays($today)));
        $expected = (int) floor($r['lead_goal'] * $elapsed / $length);

        return $r + [
            'days_left' => max(0, (int) $today->diffInDays($end)),
            'expected' => $expected,
            'state' => match (true) {
                $r['delivered'] >= $r['lead_goal'] => 'goal met',
                $r['delivered'] >= $expected => 'on pace',
                $r['delivered'] + $r['stuck'] >= $expected => 'behind: tickets',
                default => 'behind: demand',
            },
        ];
    }
}
