<?php

declare(strict_types=1);

namespace Abuse\Domain;

/** Runs the recorded events through a proposed limit, to show whether it ends the whole class of attack. */
final class Replay
{
    public const MIN_BLOCKED_PERCENT = 80;

    /**
     * @param list<array{key: string, genuine: bool}> $events
     *
     * @return array{limit: int, attack: int, attackBlocked: int, genuine: int, genuineBlocked: int, percent: int, passes: bool}
     */
    public function run(array $events, int $limit): array
    {
        $seen = [];
        $total = [0, 0];
        $blocked = [0, 0];
        // Genuine use of a shared key comes first, so a limit is never credited with sparing it by luck of order.
        usort($events, fn (array $a, array $b) => (int) $b['genuine'] <=> (int) $a['genuine']);
        foreach ($events as $event) {
            $who = (int) $event['genuine'];
            ++$total[$who];
            $seen[$event['key']] = ($seen[$event['key']] ?? 0) + 1;
            if ($seen[$event['key']] > $limit) {
                ++$blocked[$who];
            }
        }
        $percent = 0 === $total[0] ? 0 : intdiv(100 * $blocked[0], $total[0]);

        return [
            'limit' => $limit, 'attack' => $total[0], 'attackBlocked' => $blocked[0],
            'genuine' => $total[1], 'genuineBlocked' => $blocked[1], 'percent' => $percent,
            'passes' => $percent >= self::MIN_BLOCKED_PERCENT && 0 === $blocked[1],
        ];
    }
}
