<?php

declare(strict_types=1);

namespace Abuse\Domain;

/** Who each containment choice would restrict, worked out from shared devices, cards and networks. */
final class Response
{
    public const OPTIONS = [
        'own' => 'Each team restricts only what it flagged',
        'linked' => 'Restrict every account on a linked device or card',
        'network' => 'Block every network the flagged accounts used',
    ];

    /**
     * Devices and cards are followed link by link; a network is not, because strangers share one.
     *
     * @param list<array{name: string, genuine: bool, device: string, card: ?string, network: string, flags: array<string, string>}> $accounts
     *
     * @return array{restricted: list<string>, stopped: int, attackers: int, genuineHit: int}
     */
    public function outcome(string $option, array $accounts): array
    {
        $hit = array_values(array_filter($accounts, fn (array $a) => [] !== $a['flags']));
        if ('network' === $option) {
            $networks = array_column($hit, 'network');
            $hit = array_values(array_filter($accounts, fn (array $a) => \in_array($a['network'], $networks, true)));
        } elseif ('linked' === $option) {
            do {
                $before = \count($hit);
                $devices = array_column($hit, 'device');
                $cards = array_filter(array_column($hit, 'card'));
                $hit = array_values(array_filter($accounts, fn (array $a) => [] !== $a['flags'] || \in_array($a['device'], $devices, true) || \in_array($a['card'], $cards, true)));
            } while (\count($hit) > $before);
        }
        $genuine = \count(array_filter($hit, fn (array $a) => $a['genuine']));

        return [
            'restricted' => array_column($hit, 'name'),
            'stopped' => \count($hit) - $genuine,
            'attackers' => \count(array_filter($accounts, fn (array $a) => !$a['genuine'])),
            'genuineHit' => $genuine,
        ];
    }
}
