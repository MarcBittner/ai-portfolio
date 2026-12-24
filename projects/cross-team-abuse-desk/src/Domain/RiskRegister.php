<?php

declare(strict_types=1);

namespace Abuse\Domain;

final class RiskRegister
{
    /**
     * @param array<string, mixed> $campaign
     * @param array{option: string, stopped: int, attackers: int, genuineHit: int}|null $response
     *
     * @return array{level: string, sentence: string, next: string}
     */
    public function entry(array $campaign, ?array $response, ?int $closedLimit): array
    {
        $contained = null !== $response && $response['stopped'] === $response['attackers'];
        $level = match (true) {
            $contained && null !== $closedLimit => 'Low',
            $contained || null !== $closedLimit => 'Medium',
            default => 'High',
        };
        $now = match (true) {
            null === $response => 'No action has been taken on the current accounts.',
            default => \sprintf('%d of %d attacking accounts are restricted, at a cost of %d genuine member%s restricted by mistake.', $response['stopped'], $response['attackers'], $response['genuineHit'], 1 === $response['genuineHit'] ? '' : 's'),
        };
        $fix = null === $closedLimit
            ? \sprintf('The weakness is still open. %s owes a fix within %d days.', $campaign['owner'], $campaign['dueDays'])
            : \sprintf('The weakness is closed: %s now limits %s to %d.', $campaign['owner'], $campaign['control']['unit'], $closedLimit);
        $next = match (true) {
            !$contained => 'Contain the remaining accounts.',
            null === $closedLimit => \sprintf('Ship and verify the %s fix.', $campaign['owner']),
            default => 'Watch for the pattern returning.',
        };

        return ['level' => $level, 'sentence' => $campaign['risk'].' '.$now.' '.$fix, 'next' => $next];
    }
}
