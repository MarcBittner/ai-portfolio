<?php
declare(strict_types=1);

namespace Club;

/** Static review of a single-table MySQL SELECT against Schema::tables(). It reads SQL text; it does not run EXPLAIN. */
final class QueryReviewer
{
    /** @return array<string, mixed> */
    public function review(string $sql): array
    {
        $sql = trim(preg_replace('/\s+/', ' ', $sql) ?? '', " ;");
        if (!preg_match('/^select\s.+?\sfrom\s+`?(\w+)`?/i', $sql, $m)) {
            throw new \InvalidArgumentException('only a SELECT ... FROM <table> statement is reviewed');
        }
        $table = strtolower($m[1]);
        $tables = Schema::tables();
        if (!isset($tables[$table])) {
            throw new \InvalidArgumentException('unknown table: ' . $table);
        }
        $indexes = $tables[$table]['indexes'];
        $where = preg_match('/\swhere\s(.+?)(?:\sgroup by\s|\sorder by\s|\slimit\s|$)/i', $sql, $w) ? $w[1] : '';
        $orderBy = preg_match('/\sorder by\s(.+?)(?:\slimit\s|$)/i', $sql, $o) ? $o[1] : '';

        $findings = [];
        $eq = [];
        $range = [];
        foreach (preg_split('/\sand\s/i', $where) ?: [] as $cond) {
            $cond = trim($cond);
            if ($cond === '') {
                continue;
            }
            if (preg_match('/^(date|year|month|lower|upper|substr|concat)\(\s*`?(\w+)`?\s*\)/i', $cond, $fn)) {
                $findings[] = $this->f('high', 'Function on a column in WHERE', "{$fn[1]}({$fn[2]}) hides {$fn[2]} from any index. Compare the bare column to a range instead.");
                $range[] = strtolower($fn[2]);
            } elseif (preg_match('/^`?(\w+)`?\s+like\s+\'%/i', $cond, $lk)) {
                $findings[] = $this->f('high', 'Leading wildcard LIKE', "{$lk[1]} LIKE '%...' cannot use a B-tree index and scans the table. Use a prefix match, a reversed-suffix column or a FULLTEXT index.");
            } elseif (preg_match('/^`?(\w+)`?\s*(=|is null)/i', $cond, $c)) {
                $eq[] = strtolower($c[1]);
            } elseif (preg_match('/^`?(\w+)`?\s*(<=|>=|<|>|between|like|in)\b/i', $cond, $c)) {
                $range[] = strtolower($c[1]);
            }
        }
        $eq = array_values(array_unique($eq));
        $range = array_values(array_unique($range));

        $orderCols = [];
        if ($orderBy !== '') {
            foreach (explode(',', $orderBy) as $part) {
                $orderCols[] = strtolower(trim(preg_replace('/\s+(asc|desc)$/i', '', trim($part)) ?? '', '` '));
            }
        }

        if (preg_match('/^select\s+(distinct\s+)?\*/i', $sql)) {
            $findings[] = $this->f('low', 'SELECT *', 'Name the columns. A covering index only works when the select list is known, and wide rows cost buffer-pool memory.');
        }
        if (preg_match('/\soffset\s+(\d+)/i', $sql, $off) && (int) $off[1] >= 1000) {
            $findings[] = $this->f('high', 'Deep OFFSET', "OFFSET {$off[1]} reads and discards that many rows on every page. Page by the last seen key (WHERE id > ? ORDER BY id LIMIT n).");
        }
        if (!preg_match('/\slimit\s/i', $sql)) {
            $findings[] = $this->f('medium', 'No LIMIT', 'An unbounded read on a table of this size can pull millions of rows into one request.');
        }

        $wanted = array_merge($eq, array_slice($range, 0, 1));
        foreach ($orderCols as $c) {
            if ($c !== '' && !in_array($c, $wanted, true) && !in_array($c, $range, true)) {
                $wanted[] = $c;
            }
        }
        $wanted = array_values(array_unique(array_filter($wanted, static fn (string $c): bool => $c !== '')));

        $covered = $this->bestPrefix($indexes, $wanted);
        $suggestion = null;
        if ($wanted !== [] && $covered < min(count($wanted), 3)) {
            $cols = array_slice($wanted, 0, 4);
            $name = 'idx_' . implode('_', $cols);
            $suggestion = [
                'ddl' => 'ALTER TABLE ' . $table . ' ADD INDEX ' . $name . ' (' . implode(', ', $cols) . '), ALGORITHM=INPLACE, LOCK=NONE;',
                'why' => 'Equality columns first, then the range column, then the sort column, so the sort is read from the index and a filesort is avoided.',
                'online' => 'InnoDB adds a secondary index online; on ' . number_format($tables[$table]['rows']) . ' rows schedule it off-peak and watch replica lag.',
            ];
            array_unshift($findings, $this->f('high', 'No index serves this filter', 'Best existing index covers ' . $covered . ' of ' . count($wanted) . ' filter/sort columns (' . implode(', ', $wanted) . ').'));
        } elseif ($wanted !== []) {
            $findings[] = $this->f('ok', 'Index coverage', 'An existing index serves the filter and sort columns.');
        }

        return [
            'table' => $table,
            'table_rows' => $tables[$table]['rows'],
            'filter_columns' => ['equality' => $eq, 'range' => $range],
            'sort_columns' => $orderCols,
            'existing_indexes' => $indexes,
            'findings' => $findings,
            'suggested_index' => $suggestion,
            'verdict' => $this->verdict($findings),
        ];
    }

    /** @param array<string, list<string>> $indexes @param list<string> $wanted */
    private function bestPrefix(array $indexes, array $wanted): int
    {
        $best = 0;
        foreach ($indexes as $cols) {
            $n = 0;
            foreach ($cols as $i => $col) {
                if (($wanted[$i] ?? null) === $col || (in_array($col, $wanted, true) && $i === $n)) {
                    $n++;
                } else {
                    break;
                }
            }
            $best = max($best, $n);
        }
        return $best;
    }

    /** @param list<array<string, string>> $findings */
    private function verdict(array $findings): string
    {
        $sev = array_column($findings, 'severity');
        if (in_array('high', $sev, true)) {
            return 'change before launch';
        }
        return in_array('medium', $sev, true) ? 'fix soon' : 'acceptable';
    }

    /** @return array<string, string> */
    private function f(string $severity, string $title, string $detail): array
    {
        return ['severity' => $severity, 'title' => $title, 'detail' => $detail];
    }
}
