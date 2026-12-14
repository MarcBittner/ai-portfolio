<?php
declare(strict_types=1);

namespace Club;

final class AdrWriter
{
    /**
     * @param array<string, mixed> $cmp output of CostEstimator::compare()
     * @param list<array<string, mixed>> $reviews outputs of QueryReviewer::review()
     */
    public function write(array $cmp, array $reviews): string
    {
        $sc = $cmp['scenario'];
        $b = $cmp['baseline'];
        $p = $cmp['proposed'];
        $delta = $cmp['delta_monthly'];
        $sign = $delta >= 0 ? '+' : '-';
        $blockers = array_filter($reviews, static fn (array $r): bool => $r['verdict'] === 'change before launch');

        $out = [];
        $out[] = '# ADR: ' . $sc['title'];
        $out[] = '';
        $out[] = '## Context';
        $out[] = $sc['story'];
        $out[] = '';
        $out[] = '## Decision';
        $out[] = sprintf(
            'Run %d application tasks and %s%s. Estimated monthly AWS cost moves from $%s to $%s (%s$%s).',
            $p['tasks'],
            $p['rds_class'],
            !empty($cmp['options']['cache']) ? ' behind a Redis read-through cache' : ' without a cache',
            number_format($b['monthly_total'], 2),
            number_format($p['monthly_total'], 2),
            $sign,
            number_format(abs($delta), 2),
        );
        if (!empty($cmp['options']['savings_plan'])) {
            $out[] = sprintf('A 1-year compute savings plan is assumed (-$%s per month on tasks and database).', number_format($p['savings_plan_discount'], 2));
        }
        $out[] = '';
        $out[] = '## Database';
        $out[] = sprintf('Expected primary load: %d queries per second against %s.', $p['db_qps'], $p['rds_class']);
        foreach ($reviews as $r) {
            $line = '- ' . $r['table'] . ': ' . $r['verdict'];
            if ($r['suggested_index'] !== null) {
                $line .= ' - ' . $r['suggested_index']['ddl'];
            }
            $out[] = $line;
        }
        $out[] = '';
        $out[] = '## Consequences';
        $out[] = $blockers === []
            ? '- No query in this review blocks the change.'
            : '- ' . count($blockers) . ' reviewed quer' . (count($blockers) === 1 ? 'y' : 'ies') . ' must change before launch; the instance size above assumes they do.';
        $out[] = '- Cost figures are list-price estimates; confirm with the cost explorer after the first full week.';
        if ($cmp['delta_without_levers'] > $delta) {
            $out[] = sprintf('- The cache and savings plan together save about $%s per month against the plain scale-out.', number_format($cmp['delta_without_levers'] - $delta, 2));
        }
        return implode("\n", $out) . "\n";
    }
}
