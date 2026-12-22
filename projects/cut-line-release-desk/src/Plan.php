<?php

declare(strict_types=1);

namespace Desk;

/** The monthly cycle: capacity after non-engineering work, one cut line, and the written risk statement. */
final class Plan
{
    /**
     * @param list<array<string,mixed>> $items in priority order
     * @param array<string,int> $cycle
     * @return array<string,mixed>
     */
    public static function build(array $items, array $cycle): array
    {
        $gross = $cycle['engineers'] * $cycle['workdays'];
        $other = $cycle['oncall'] + $cycle['toil'] + $cycle['incidents'] + $cycle['leave'];
        $capacity = max(0, $gross - $other);
        $used = 0;
        $cut = false;
        $risks = [];
        foreach ($items as &$item) {
            $cut = $cut || $used + $item['days'] > $capacity;
            $item['committed'] = !$cut;
            if (!$cut) {
                $used += $item['days'];
                if ($item['needs_team'] !== '' && !$item['agreed']) {
                    $risks[] = "{$item['title']}: not yet agreed with the {$item['needs_team']}.";
                }
                if ($item['unknown'] !== '') {
                    $risks[] = "{$item['title']}: unknown, {$item['unknown']}.";
                }
            }
        }
        unset($item);
        $committed = array_values(array_filter($items, fn (array $i) => $i['committed']));
        $below = array_values(array_filter($items, fn (array $i) => !$i['committed']));
        $share = $gross > 0 ? (int) round(100 * $other / $gross) : 0;

        $lines = ["Committed for December ({$used} of {$capacity} engineering days):"];
        foreach ($committed as $i) {
            $lines[] = "- {$i['title']} ({$i['days']} days)";
        }
        $lines[] = 'Not doing this month:';
        foreach ($below as $i) {
            $lines[] = "- {$i['title']}";
        }
        $lines[] = 'Risks to the dates:';
        foreach ($risks ?: ['None recorded.'] as $r) {
            $lines[] = "- {$r}";
        }
        $lines[] = "{$share}% of the team's days go to on-call, toil, incident actions and leave.";
        $statement = implode("\n", $lines);

        return [
            'items' => $items,
            'cycle' => $cycle,
            'capacity' => $capacity,
            'used' => $used,
            'other_share' => $share,
            'risks' => $risks,
            'statement' => $statement,
            'fingerprint' => substr(hash('sha256', $statement), 0, 12),
        ];
    }
}
