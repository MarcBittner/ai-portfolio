<?php

declare(strict_types=1);

namespace Desk;

/** Does what a buyer does: opens the list, presses Next until it ends, then opens each order by its number. */
final class Walk
{
    /**
     * @param array<string, mixed> $case
     * @return array<string, mixed>
     */
    public static function run(array $case, string $changeFile): array
    {
        $shop = new Shop($case['orders'], $changeFile);
        $limit = count($case['orders']) + 3;
        $pages = [];
        $after = null;
        do {
            $page = $shop->ask(Shop::LIST_QUERY, ['first' => $case['pageSize'], 'after' => $after], $case['viewer']);
            $pages[] = $page;
            if (count($pages) === 1 && $case['late'] !== null) {
                $shop->add($case['late']);
            }
            $info = $page['response']['data']['orders']['pageInfo'] ?? null;
            $after = $info['endCursor'] ?? null;
            $more = $info['hasNextPage'] ?? false;
        } while ($more && $after !== null && count($pages) < $limit);

        $byId = [];
        foreach ($case['orders'] as $order) {
            $byId[] = $shop->ask(Shop::ONE_QUERY, ['id' => $order['id']], $case['viewer']);
        }

        return ['pages' => $pages, 'byId' => $byId, 'endless' => $more && count($pages) >= $limit, 'deadEnd' => $more && $after === null];
    }
}
