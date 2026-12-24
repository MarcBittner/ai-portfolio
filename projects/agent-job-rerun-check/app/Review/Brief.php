<?php

namespace App\Review;

/** The message to send back to the agent: what is wrong, and what must hold when it is done. */
final class Brief
{
    public static function write(array $jobs, Facts $facts): string
    {
        $out = [];
        foreach ($jobs as $job) {
            if (! $job['findings']) {
                continue;
            }
            $out[] = "Change {$job['name']}. Keep what it does, and correct this:";
            foreach ($job['findings'] as $n => $f) {
                $out[] = ($n + 1).". Line {$f['line']}: {$f['title']}. {$f['text']} {$f['ask']}";
            }
            $done = [];
            foreach ($job['scenarios'] as $s) {
                $bad = array_filter($s['counts'], fn ($c, $i) => $c !== 1 && $job['effects'][$i]['kind'] !== 'mail' && ! ($c > 1 && $job['effects'][$i]['harmless']), ARRAY_FILTER_USE_BOTH);
                if ($bad) {
                    $names = implode(' and ', array_map(fn ($i) => $job['effects'][$i]['label'], array_keys($bad)));
                    $done[] = '- When '.Findings::scenario($s).($s['kind'] === 'two' ? '' : ' and the job runs again').", $names happened exactly once.";
                }
            }
            if ($job['load']['loops']) {
                $done[] = '- With '.number_format($facts->items).' orders waiting, no single job needs more than '.$job['load']['timeout'].' s.';
            }
            array_push($out, '', ...($done ? ['Done means, shown by tests:', ...$done, ''] : []));
        }

        return trim(implode("\n", $out));
    }
}
