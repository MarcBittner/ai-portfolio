<?php

declare(strict_types=1);

namespace Desk;

use RuntimeException;

/** What a test holds: a signed-in buyer of one company, looking at one set of orders. */
final class Buyer
{
    private Shop $shop;

    /** @param list<array<string, mixed>> $orders */
    public function __construct(private readonly int $company, private readonly array $orders)
    {
        $this->shop = new Shop($orders, TestKit::$changeFile);
    }

    /** @return array{nodes: list<array<string, mixed>>, pageInfo: array{endCursor: ?string, hasNextPage: bool}} */
    public function page(int $first, ?string $after = null): array
    {
        $this->tried($first);

        return $this->data(Shop::LIST_QUERY, ['first' => $first, 'after' => $after])['orders'];
    }

    /**
     * Presses Next until the list ends. An order that $arrives is placed after page 1 was read.
     *
     * @param array<string, mixed>|null $arrives
     * @return list<array<string, mixed>> the orders as they were shown
     */
    public function pageThrough(int $first, ?array $arrives = null): array
    {
        $shown = [];
        $after = null;
        for ($number = 1; $number <= count($this->orders) + 3; $number++) {
            $page = $this->page($first, $after);
            if ($number > 1 && $page['nodes'] === []) {
                throw new RuntimeException("page $number is empty");
            }
            if (count($page['nodes']) > $first) {
                throw new RuntimeException("page $number holds more orders than asked for");
            }
            array_push($shown, ...$page['nodes']);
            if ($number === 1 && $arrives !== null) {
                $this->shop->add($arrives);
                TestKit::$tried[array_key_last(TestKit::$tried)]['late'] = $arrives;
            }
            if (!$page['pageInfo']['hasNextPage']) {
                return $shown;
            }
            $after = $page['pageInfo']['endCursor'] ?? throw new RuntimeException("page $number gives no way to ask for the next one");
        }
        throw new RuntimeException('the list never ends');
    }

    /** @return array<string, mixed>|null */
    public function open(int $id): ?array
    {
        $this->tried(0);

        return $this->data(Shop::ONE_QUERY, ['id' => $id])['order'];
    }

    public function statementsForPage(int $first): int
    {
        $this->tried($first);

        return count($this->shop->ask(Shop::LIST_QUERY, ['first' => $first, 'after' => null], $this->company)['sql']);
    }

    /** Remembers which orders a test looked at. A page size of 0 means it opened one by its number. */
    private function tried(int $pageSize): void
    {
        TestKit::$tried[] = ['viewer' => $this->company, 'pageSize' => $pageSize, 'orders' => $this->orders, 'late' => null];
    }

    /**
     * @param array<string, mixed> $variables
     * @return array<string, mixed>
     */
    private function data(string $query, array $variables): array
    {
        $response = $this->shop->ask($query, $variables, $this->company)['response'];
        if (isset($response['errors'])) {
            $error = $response['errors'][0];
            throw new RuntimeException($error['extensions']['debugMessage'] ?? $error['message']);
        }

        return $response['data'];
    }
}
