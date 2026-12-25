<?php

declare(strict_types=1);

namespace StockPush;

/** Four small tables, checked row by row. */
final class Input
{
    public const MOST = 300;
    private const COLUMNS = [
        'Stock' => ['part', 'on_hand'],
        'Products' => ['product', 'part', 'quantity'],
        'Channels' => ['channel', 'updates_per_minute', 'delay_minutes'],
        'Listings' => ['channel', 'product', 'shown', 'sales_per_hour'],
    ];

    /**
     * @param array<string|int,int> $stock
     * @param array<string|int,array<string|int,int>> $products
     * @param array<string|int,array{perMinute:int,delay:int}> $channels
     * @param list<array{channel:string,product:string,shown:int,rate:float}> $listings
     */
    private function __construct(
        public readonly array $stock,
        public readonly array $products,
        public readonly array $channels,
        public readonly array $listings,
    ) {
    }

    public static function read(string $stock, string $products, string $channels, string $listings): self
    {
        $parts = [];
        foreach (self::rows('Stock', $stock) as $at => [$part, $n]) {
            isset($parts[$part]) && throw new BadInput("$at: $part is already there");
            $parts[$part] = self::whole($at, 'on_hand', $n, 0, 100000);
        }
        $recipes = [];
        foreach (self::rows('Products', $products) as $at => [$product, $part, $n]) {
            isset($parts[$part]) || throw new BadInput("$at: no part $part in the stock table");
            isset($recipes[$product][$part]) && throw new BadInput("$at: $product already has $part");
            $recipes[$product][$part] = self::whole($at, 'quantity', $n, 1, 1000);
        }
        $outlets = [];
        foreach (self::rows('Channels', $channels) as $at => [$channel, $perMinute, $delay]) {
            isset($outlets[$channel]) && throw new BadInput("$at: $channel is already there");
            $outlets[$channel] = [
                'perMinute' => self::whole($at, 'updates_per_minute', $perMinute, 1, 1000),
                'delay' => self::whole($at, 'delay_minutes', $delay, 0, 60),
            ];
        }
        $rows = $seen = [];
        foreach (self::rows('Listings', $listings) as $at => [$channel, $product, $shown, $rate]) {
            isset($outlets[$channel]) || throw new BadInput("$at: no channel $channel in the channel table");
            isset($recipes[$product]) || throw new BadInput("$at: no product $product in the product table");
            isset($seen["$channel\n$product"]) && throw new BadInput("$at: $product is already listed on $channel");
            $seen["$channel\n$product"] = true;
            if (!preg_match('/^\d{1,5}(\.\d{1,3})?$/', $rate)) {
                throw new BadInput("$at: sales_per_hour needs a number from 0 to 99999");
            }
            $rows[] = ['channel' => $channel, 'product' => $product, 'shown' => self::whole($at, 'shown', $shown, 0, 100000), 'rate' => (float) $rate];
        }
        return new self($parts, $recipes, $outlets, $rows);
    }

    private static function whole(string $at, string $name, string $value, int $low, int $high): int
    {
        if (!preg_match('/^\d{1,6}$/', $value) || (int) $value < $low || (int) $value > $high) {
            throw new BadInput("$at: $name needs a whole number from $low to $high");
        }
        return (int) $value;
    }

    /** @return iterable<string,list<string>> */
    private static function rows(string $table, string $csv): iterable
    {
        if (!mb_check_encoding($csv, 'UTF-8')) {
            throw new BadInput("$table: is not UTF-8 text");
        }
        $csv = trim(str_replace(["\u{FEFF}", "\r\n", "\r"], ['', "\n", "\n"], $csv));
        if ($csv === '') {
            throw new BadInput("$table: is empty");
        }
        $lines = explode("\n", $csv);
        $between = substr_count($lines[0], ';') > substr_count($lines[0], ',') ? ';' : ',';
        $columns = self::COLUMNS[$table];
        $header = array_map(static fn (?string $c): string => strtolower(trim((string) $c)), str_getcsv($lines[0], $between, '"', ''));
        if ($header !== $columns) {
            throw new BadInput("$table: needs the columns " . implode(', ', $columns) . ', in this order');
        }
        if (count($lines) < 2) {
            throw new BadInput("$table: has no rows under its header");
        }
        if (count($lines) > self::MOST + 1) {
            throw new BadInput("$table: takes at most " . self::MOST . ' rows');
        }
        foreach (array_slice($lines, 1, null, true) as $n => $line) {
            if (trim($line) === '') {
                continue;
            }
            $at = "$table, row " . ($n + 1);
            $cells = array_map(static fn (?string $c): string => trim((string) $c), str_getcsv($line, $between, '"', ''));
            if (count($cells) !== count($columns)) {
                throw new BadInput("$at: has " . count($cells) . ' cells and needs ' . count($columns));
            }
            foreach ($cells as $i => $cell) {
                if ($cell === '' || mb_strlen($cell) > 60) {
                    throw new BadInput("$at: {$columns[$i]} is empty or longer than 60 characters");
                }
            }
            yield $at => $cells;
        }
    }
}
