<?php

declare(strict_types=1);

namespace Desk;

/** The four delivery numbers, computed from the change records. */
final class Delivery
{
    public const DAYS = 90;
    private const STAGES = [
        'build_h' => 'Writing the change',
        'wait_review_h' => 'Waiting for review',
        'review_h' => 'Review and fixes',
        'wait_release_h' => 'Waiting for release',
    ];

    /**
     * @param list<array<string,mixed>> $rows
     * @return array<string,mixed>
     */
    public static function summary(array $rows): array
    {
        $perWeek = count($rows) / (self::DAYS / 7);
        $lead = self::median(array_map(self::leadHours(...), $rows)) / 24;
        $failed = array_filter($rows, fn (array $r) => $r['failed']);
        $rate = $rows ? 100 * count($failed) / count($rows) : 0.0;
        $restore = self::median(array_map(fn (array $r) => (float) $r['restore_min'], array_values($failed)));

        $stages = [];
        foreach (self::STAGES as $key => $label) {
            $stages[] = ['label' => $label, 'hours' => round(self::median(array_map(fn (array $r) => (float) $r[$key], $rows)), 1)];
        }
        $slowest = $stages ? max(array_column($stages, 'hours')) : 0;
        foreach ($stages as &$s) {
            $s['bottleneck'] = $s['hours'] === $slowest;
        }
        unset($s);

        $split = [];
        foreach ([true => 'AI-assisted', false => 'Hand-written'] as $flag => $label) {
            $group = array_values(array_filter($rows, fn (array $r) => (bool) $r['ai_assisted'] === (bool) $flag));
            $split[] = [
                'label' => $label,
                'changes' => count($group),
                'lead_days' => round(self::median(array_map(self::leadHours(...), $group)) / 24, 1),
                'failure_pct' => $group ? (int) round(100 * count(array_filter($group, fn (array $r) => $r['failed'])) / count($group)) : 0,
            ];
        }

        return [
            'numbers' => [
                ['name' => 'Deploys per week', 'value' => (string) round($perWeek, 1), 'band' => self::band($perWeek >= 7, $perWeek >= 1, $perWeek >= 0.25)],
                ['name' => 'Lead time (median days)', 'value' => (string) round($lead, 1), 'band' => self::band($lead < 1, $lead <= 7, $lead <= 30)],
                ['name' => 'Change failure rate', 'value' => round($rate) . '%', 'band' => self::band($rate <= 5, $rate <= 20, $rate <= 30)],
                ['name' => 'Time to restore (median min)', 'value' => (string) round($restore), 'band' => self::band($restore < 60, $restore < 1440, $restore < 10080)],
            ],
            'stages' => $stages,
            'split' => $split,
        ];
    }

    private static function band(bool $elite, bool $high, bool $medium): string
    {
        return match (true) {
            $elite => 'Elite',
            $high => 'High',
            $medium => 'Medium',
            default => 'Low',
        };
    }

    /** @param array<string,mixed> $r */
    private static function leadHours(array $r): float
    {
        return (float) $r['build_h'] + (float) $r['wait_review_h'] + (float) $r['review_h'] + (float) $r['wait_release_h'];
    }

    /** @param list<float> $values */
    private static function median(array $values): float
    {
        if (!$values) {
            return 0.0;
        }
        sort($values);
        $mid = intdiv(count($values), 2);

        return count($values) % 2 ? $values[$mid] : ($values[$mid - 1] + $values[$mid]) / 2;
    }
}
