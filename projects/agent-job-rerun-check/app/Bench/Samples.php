<?php

namespace App\Bench;

use App\Review\Facts;
use App\Review\Review;

final class Samples
{
    private const LIST = [
        ['id' => 'SendOrders1', 'task' => 'Send paid orders to the supplier', 'name' => 'First try', 'next' => 'SendOrders2'],
        ['id' => 'SendOrders2', 'task' => 'Send paid orders to the supplier', 'name' => 'Second try', 'next' => 'SendOrders3'],
        ['id' => 'SendOrders3', 'task' => 'Send paid orders to the supplier', 'name' => 'Third try', 'next' => null,
            'tables' => "orders: 1800000 rows, index status\nmerchants: 5200 rows\nwallet_entries: 2400000 rows, unique order_id",
            'note' => 'This try comes with a migration: a unique index on wallet_entries.order_id. It is entered under Tables.'],
        ['id' => 'RefundOrders1', 'task' => 'Refund cancelled orders', 'name' => 'First try', 'next' => 'RefundOrders2'],
        ['id' => 'RefundOrders2', 'task' => 'Refund cancelled orders', 'name' => 'Second try', 'next' => null],
    ];

    /** @return list<array<string, ?string>> */
    public static function all(): array
    {
        return array_map(fn ($s) => $s + ['code' => self::code($s['id']), 'tables' => Facts::defaults()['tables'], 'note' => null], self::LIST);
    }

    public static function code(string $id): string
    {
        return file_get_contents(base_path("samples/$id.php"));
    }

    /** The sample that has exactly this code, because only code that ships with the app is ever run. */
    public static function matching(string $code): ?array
    {
        $code = str_replace("\r\n", "\n", trim($code));

        return collect(self::all())->first(fn ($s) => trim($s['code']) === $code);
    }

    /** @return list<?list<array<string, int>>> per job, per row of the table: what really arrived */
    public static function measure(string $id, Facts $facts): array
    {
        $unique = $facts->unique('wallet_entries', ['order_id']);
        $out = [];
        foreach (Review::of(self::code($id), $facts)['jobs'] as $job) {
            $known = array_filter($job['effects'], fn ($e) => $e['kind'] !== 'dispatch');
            $out[] = ! $known ? null : array_map(function ($s) use ($id, $job, $unique) {
                $got = Bench::run("Samples\\$id\\{$job['name']}", $s['kind'], $s['at'] ?? $s['after'], $unique);

                return array_map(fn ($e) => $got[$e['label']] ?? 0, $job['effects']);
            }, $job['scenarios']);
        }

        return $out;
    }
}
