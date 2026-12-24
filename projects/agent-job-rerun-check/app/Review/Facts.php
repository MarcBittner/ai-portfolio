<?php

namespace App\Review;

use Illuminate\Support\Str;
use InvalidArgumentException;

/** What the code cannot show: how much data waits, how slow the other side is, what the queue does. */
final class Facts
{
    /** @param array<string, array{rows: int, indexes: list<string>, unique: list<string>}> $tables */
    private function __construct(
        public readonly int $items,
        public readonly int $inner,
        public readonly int $httpMs,
        public readonly int $queryMs,
        public readonly int $timeout,
        public readonly int $retryAfter,
        public readonly int $tries,
        public readonly array $tables,
        private readonly string $tablesText,
    ) {}

    /** @return array<string, int|string> */
    public static function defaults(): array
    {
        return [
            'items' => 600, 'inner' => 3, 'httpMs' => 180, 'queryMs' => 2, 'timeout' => 60, 'retryAfter' => 90, 'tries' => 3,
            'tables' => "orders: 1800000 rows, index status\nmerchants: 5200 rows\nwallet_entries: 2400000 rows, index order_id",
        ];
    }

    public static function from(array $input): self
    {
        $limits = [
            'items' => [1, 10_000_000, 'Orders waiting'], 'inner' => [1, 100_000, 'Rows in an inner loop'],
            'httpMs' => [0, 600_000, 'One outside call'], 'queryMs' => [0, 600_000, 'One query'],
            'timeout' => [1, 86_400, 'Job timeout'], 'retryAfter' => [1, 86_400, 'Queue retry_after'], 'tries' => [1, 100, 'Tries'],
        ];
        $n = [];
        foreach ($limits as $key => [$min, $max, $name]) {
            $v = filter_var($input[$key] ?? null, FILTER_VALIDATE_INT);
            if ($v === false || $v < $min || $v > $max) {
                throw new InvalidArgumentException("$name must be a whole number from $min to $max.");
            }
            $n[$key] = $v;
        }

        $text = $input['tables'] ?? '';
        if (! is_string($text) || strlen($text) > 20_000) {
            throw new InvalidArgumentException('Tables must be text of at most 20 KB.');
        }

        return new self(...$n, tables: self::tables($text), tablesText: $text);
    }

    /** @return array<string, int|string> what this was made from */
    public function input(): array
    {
        return ['items' => $this->items, 'inner' => $this->inner, 'httpMs' => $this->httpMs, 'queryMs' => $this->queryMs, 'timeout' => $this->timeout,
            'retryAfter' => $this->retryAfter, 'tries' => $this->tries, 'tables' => $this->tablesText];
    }

    private static function tables(string $text): array
    {
        $out = [];
        foreach (preg_split('/\R/', $text) as $i => $line) {
            if (trim($line) === '') {
                continue;
            }
            if (! preg_match('/^\s*(\w+)\s*:\s*([\d_]{1,12})\s*rows\s*((?:,\s*(?:index|unique)\s+\w+(?:\+\w+)*\s*)*)$/i', $line, $m)) {
                throw new InvalidArgumentException('Tables, line '.($i + 1).': write it like orders: 1800000 rows, index status, unique number');
            }
            preg_match_all('/(index|unique)\s+([\w+]+)/i', $m[3], $all, PREG_SET_ORDER);
            $of = fn (string $kind) => array_values(array_map(fn ($a) => $a[2], array_filter($all, fn ($a) => strtolower($a[1]) === $kind)));
            $out[$m[1]] = ['rows' => (int) str_replace('_', '', $m[2]), 'indexes' => [...$of('index'), ...$of('unique')], 'unique' => $of('unique')];
        }

        return $out;
    }

    /** Is there a unique index inside these columns? */
    public function unique(string $table, array $columns): bool
    {
        foreach ($this->tables[$table]['unique'] ?? [] as $index) {
            if (! array_diff(explode('+', $index), $columns)) {
                return true;
            }
        }

        return in_array('id', $columns, true);
    }

    /** Rows a query has to read, or null when the table is not described. */
    public function scanned(string $table, array $columns): ?int
    {
        $t = $this->tables[$table] ?? null;
        if (! $t || in_array('id', $columns, true)) {
            return null;
        }
        foreach ($t['indexes'] as $index) {
            if (in_array(Str::before($index, '+'), $columns, true)) {
                return null;
            }
        }

        return $t['rows'];
    }
}
