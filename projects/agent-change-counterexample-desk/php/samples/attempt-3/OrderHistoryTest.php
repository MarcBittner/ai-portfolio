<?php

declare(strict_types=1);

// order(number, company, placed at, [[quantity, unit cents], ...], discount in hundredths of a percent, invoice)

it('lists the newest order first', function () {
    $buyer = buyer(1, [order(1, 1, '2026-11-02 09:00:00'), order(2, 1, '2026-11-03 09:00:00')]);
    same([2, 1], array_column($buyer->page(first: 10)['nodes'], 'id'));
});

it('pages through the whole list', function () {
    $buyer = buyer(1, [
        order(1, 1, '2026-11-02 09:00:00'),
        order(2, 1, '2026-11-03 09:00:00'),
        order(3, 1, '2026-11-04 09:00:00'),
    ]);
    same([3, 2, 1], array_column($buyer->pageThrough(first: 2), 'id'));
});

it('hides orders of another company', function () {
    $buyer = buyer(1, [order(1, 1, '2026-11-02 09:00:00'), order(2, 2, '2026-11-03 09:00:00')]);
    same([1], array_column($buyer->pageThrough(first: 10), 'id'));
    same(null, $buyer->open(2));
});

it('takes the contract discount off the total', function () {
    $buyer = buyer(1, [order(1, 1, '2026-11-02 09:00:00', [[3, 2000], [1, 500]], discountBp: 1000)]);
    same(5850, $buyer->open(1)['totalCents']);
});

it('shows an order that has no invoice yet', function () {
    $buyer = buyer(1, [order(1, 1, '2026-11-02 09:00:00', invoice: null)]);
    same(null, $buyer->page(first: 10)['nodes'][0]['invoiceNumber']);
});

it('keeps orders placed in the same second', function () {
    $buyer = buyer(1, [order(1, 1, '2026-11-02 09:00:00'), order(2, 1, '2026-11-02 09:00:00')]);
    same([2, 1], array_column($buyer->pageThrough(first: 1), 'id'));
});

it('hides another company\'s order placed in the same second', function () {
    $buyer = buyer(1, [
        order(1, 1, '2026-11-02 09:00:00'),
        order(2, 2, '2026-11-02 09:00:00'),
        order(3, 1, '2026-11-02 09:00:00'),
    ]);
    same([3, 1], array_column($buyer->pageThrough(first: 1), 'id'));
});
