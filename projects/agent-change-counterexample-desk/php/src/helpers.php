<?php

declare(strict_types=1);

use Desk\Buyer;
use Desk\TestKit;

function it(string $name, callable $body): void
{
    TestKit::it($name, $body);
}

function same(mixed $expected, mixed $actual): void
{
    TestKit::same($expected, $actual);
}

function buyer(int $company, array $orders): Buyer
{
    return new Buyer($company, $orders);
}

/** @param list<array{int, int}> $lines quantity and unit price in cents */
function order(int $id, int $company, string $placedAt, array $lines = [[1, 1000]], int $discountBp = 0, ?string $invoice = 'INV'): array
{
    return [
        'id' => $id,
        'company' => $company,
        'placedAt' => $placedAt,
        'discountBp' => $discountBp,
        'invoice' => $invoice,
        'lines' => array_map(static fn (array $l) => ['quantity' => $l[0], 'unitCents' => $l[1]], $lines),
    ];
}
