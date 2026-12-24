<?php

namespace App\Review;

use Illuminate\Support\Str;

/** Severity: stop = do not merge, fix = correct now or soon, note = a choice to make knowingly. */
final class Findings
{
    private const N_PLUS_ONE_FROM = 100;

    private const SCAN_FROM = 10_000;

    public static function of(array $job, Simulator $plain, Facts $facts): array
    {
        $out = [...self::effects($job), ...self::load($job, $plain, $facts), ...self::shape($job, $plain, $facts)];
        $rank = ['stop' => 0, 'fix' => 1, 'note' => 2];
        $harm = fn ($f) => in_array($f['id'], ['twice', 'lost'], true) ? 0 : 1;
        usort($out, fn ($a, $b) => [$rank[$a['severity']], $harm($a), $a['line']] <=> [$rank[$b['severity']], $harm($b), $b['line']]);

        return $out;
    }

    private static function make(string $id, string $severity, int $line, string $title, string $text, string $ask, array $more = []): array
    {
        return compact('id', 'severity', 'line', 'title', 'text', 'ask') + $more;
    }

    public static function scenario(array $s): string
    {
        return match ($s['kind']) {
            'kill' => "the worker dies right after line {$s['line']} ({$s['step']})",
            'refuse' => "the other side refuses the call on line {$s['line']}",
            default => 'two workers run the job at the same time',
        };
    }

    private static function effects(array $job): array
    {
        $out = [];
        foreach ($job['effects'] as $i => $e) {
            $twice = array_values(array_filter($job['scenarios'], fn ($s) => $s['counts'][$i] > 1));
            $lost = array_values(array_filter($job['scenarios'], fn ($s) => $s['counts'][$i] < 1));
            $name = $e['label'];
            if ($twice) {
                $when = 'This happens when '.self::scenario($twice[0]).(count($twice) > 1 ? ', and in '.(count($twice) - 1).' more '.Str::plural('case', count($twice) - 1) : '');
                $out[] = match ($e['kind']) {
                    'mail' => self::make('mail_twice', 'note', $e['line'], "The $name can go out twice",
                        "$when. That is a nuisance, not lost money.", 'Leave the mail where it is, or send it from its own job. Say which in the pull request.'),
                    'dispatch' => self::make('dispatch_twice', 'fix', $e['line'], "$name twice", "$when. Harmless only if {$e['target']} may run twice.",
                        "Show that {$e['target']} may run twice for the same id.", ['target' => $e['target']]),
                    'http' => self::make('twice', 'stop', $e['line'], "$name can happen twice", "$when. The next run calls again, and the other side cannot tell that it is the same order.",
                        'Send an idempotency key that is the same on every try, for example built from the order id. Confirm that the other side honours it.'),
                    default => self::make('twice', 'stop', $e['line'], "$name can happen twice", "$when.",
                        'Write the row with firstOrCreate on a column that has a unique index, so that a second try finds the first row.'),
                };
            }
            if ($lost) {
                $when = 'This happens when '.self::scenario($lost[0]);
                $why = $lost[0]['kind'] === 'refuse' ? 'The code goes on as if it had worked, and the next run no longer picks this order up.'
                    : ($job['again'] ? (self::stuck($lost[0]) ? 'Every later try stops with an exception before it gets here.' : 'The order is already marked, so the next run skips it. Nobody finds out.') : 'The job has one try, so nobody comes back to finish it.');
                $soft = in_array($e['kind'], ['mail', 'dispatch'], true);
                $out[] = self::make($soft ? 'mail_lost' : 'lost', $soft ? 'fix' : 'stop', $e['line'], "$name can be lost", "$when. $why",
                    $lost[0]['kind'] === 'refuse' ? 'Check the answer before anything is saved: throw, or leave the order unmarked.'
                        : 'Mark the order as done only after this step, and make the step itself safe to repeat.');
            }
        }

        return $out;
    }

    private static function stuck(array $scenario): bool
    {
        $last = end($scenario['runs']) ?: [];

        return $last && end($last)['text'] === 'the job stops with an exception';
    }

    private static function load(array $job, Simulator $plain, Facts $facts): array
    {
        $out = [];
        $load = $job['load'];
        $line = $job['line'];
        $harm = (bool) array_filter($job['scenarios'], fn ($s) => $s['kind'] !== 'refuse' && array_filter($s['counts'],
            fn ($c, $i) => $c !== 1 && in_array($job['effects'][$i]['kind'], ['http', 'insert'], true), ARRAY_FILTER_USE_BOTH));
        if ($load['late']) {
            $where = $load['killedAt'] ? " at order {$load['killedAt']} of ".number_format($load['items']) : '';
            $out[] = self::make('timeout', $harm ? 'stop' : 'fix', $line, 'The queue will kill this job',
                'It needs '.Review::seconds($load['ms'])." and gets {$load['timeout']} s. The worker dies$where, ".($harm ? 'so on every run of this size a worker does die in the middle.' : 'and the next run goes on from there. Work piles up when runs are rarer than that.'),
                'Queue one job per order instead of one loop over all of them.');
        }
        if ($load['timeout'] >= $facts->retryAfter && $load['ms'] > $facts->retryAfter * 1000) {
            $out[] = self::make('given_out_twice', $harm ? 'stop' : 'fix', $line, 'The queue hands it to a second worker while the first still runs',
                "retry_after is {$facts->retryAfter} s and the timeout {$load['timeout']} s. After {$facts->retryAfter} s the queue thinks the job is gone.",
                'Keep the job timeout shorter than retry_after.');
        }
        $relations = [];
        foreach ($plain->walked as [$op, $perItem]) {
            if ($perItem && ($op['relation'] ?? null)) {
                $relations[$op['relation']] = $op['line'];
            }
        }
        if ($relations && $load['items'] >= self::N_PLUS_ONE_FROM) {
            $names = implode(', ', array_keys($relations));
            $out[] = self::make('n_plus_one', 'fix', reset($relations), "One extra query per order for $names",
                number_format($load['items'] * count($relations)).' queries that one could answer. With ten test orders nobody notices.',
                "Load it ahead: with('".implode("', '", array_keys($relations))."').");
        }
        foreach ($plain->walked as [$op, $perItem]) {
            if ($op['kind'] !== 'read' && $op['kind'] !== 'write') {
                continue;
            }
            $rows = $op['where'] ? $facts->scanned($op['table'], $op['where']) : null;
            if ($rows !== null && $rows >= self::SCAN_FROM) {
                $times = $perItem ? $load['items'] : 1;
                $out[] = self::make('scan', $perItem ? 'stop' : 'fix', $op['line'], "Reads the whole {$op['table']} table",
                    'No index starts with '.implode(' or ', array_unique($op['where'])).', so the database reads '.number_format($rows).' rows'.($times > 1 ? ', '.number_format($times).' times.' : '.'),
                    'Add an index on '.implode(' or ', array_unique($op['where'])).' in the same change.');
            }
        }
        foreach ($plain->loops as $loop) {
            $s = $loop['source'] ?? null;
            if (! $s || $loop['inner']) {
                continue;
            }
            if (! $s['paged'] && $s['all'] && ! $s['limit'] && $load['items'] >= 1000) {
                $out[] = self::make('all_in_memory', 'fix', $s['line'], 'Loads every waiting row into memory', number_format($load['items']).' models at once.', 'Use lazyById() or chunkById().');
            }
            if (self::skips($s, $plain, $load['waiting'])) {
                [$done, $all] = [self::pagedThrough($load['waiting'], $s['page']), $load['waiting']];
                $out[] = self::make('chunk', 'stop', $s['line'], "{$s['paged']}() skips orders",
                    "Each page changes the column the query filters on, so the list gets shorter while the page number goes up. One full run handles $done of $all orders, then ends without an error.",
                    'Use chunkById() or lazyById(): they go on after the last id, not after a count.');
            }
        }

        return $out;
    }

    private static function changesFilter(array $source, Simulator $plain): bool
    {
        $fields = array_map(fn ($g) => $g[0] === 'not' ? $g[1][1] : $g[1], array_filter($source['guards'], fn ($g) => $g[0] !== '?'));
        foreach ($plain->walked as [$op]) {
            foreach ($op['kind'] === 'write' ? array_keys($op['sets']) : [] as $column) {
                if (in_array($op['table'].'.'.$column, $fields, true)) {
                    return true;
                }
            }
        }

        return false;
    }

    /** Pages counted by offset over a list that gets shorter with every page. */
    public static function skips(?array $source, Simulator $plain, int $waiting): bool
    {
        return in_array($source['paged'] ?? null, ['chunk', 'each', 'lazy'], true) && $source['page'] < $waiting && self::changesFilter($source, $plain);
    }

    public static function pagedThrough(int $items, int $page): int
    {
        for ($left = $items, $offset = 0; $offset < $left; $offset += $page) {
            $left -= min($page, $left - $offset);
        }

        return $items - $left;
    }

    private static function shape(array $job, Simulator $plain, Facts $facts): array
    {
        $out = [];
        foreach ($plain->walked as [$op, $perItem]) {
            if ($op['kind'] !== 'http') {
                continue;
            }
            if (! $op['timeout']) {
                $out[] = self::make('no_timeout', 'note', $op['line'], 'The call has no timeout of its own', 'It waits up to 30 s, the default of the HTTP client, while one slow answer eats the time of the others.', 'Set timeout(), shorter than the job timeout.');
            }
            if ($op['retries'] && $op['writes'] && $op['key'] !== 'stable') {
                $out[] = self::make('blind_retry', 'stop', $op['line'], 'retry() can repeat a call that had worked', 'A timeout is not a refusal. The first call may have gone through.', 'Send an idempotency key that is the same on every try.');
            }
            if ($op['key'] === 'random') {
                $out[] = self::make('random_key', 'stop', $op['line'], 'The idempotency key is new on every try', 'It looks like protection. The other side sees a different key after a crash, so it takes the order again.', 'Build the key from the order id.');
            }
        }
        foreach (self::inTransaction($plain) as $op) {
            $out[] = $op['kind'] === 'http'
                ? self::make('call_in_transaction', 'fix', $op['line'], 'A database transaction stays open during the call', "Rows stay locked for about {$facts->httpMs} ms per order, and a rollback does not take the call back.", 'Call first, then write the rows in a short transaction.')
                : self::make('queued_too_early', 'fix', $op['line'], 'Queued before the transaction is saved', 'A fast worker starts the job before the rows exist, or runs it although they were rolled back.', 'Add afterCommit().');
        }
        if ($stop = self::stopsTheLoop($job, $plain)) {
            $out[] = self::make('blocks_the_rest', 'fix', $stop['line'], 'One refused order stops all orders behind it', 'The exception leaves the loop. The orders behind it wait for the next try. If the refusal is permanent and this order stays first in line, they never get their turn.', 'Queue one job per order, or catch the refusal, report it and go on with the next order.');
        }

        return $out;
    }

    private static function inTransaction(Simulator $plain): array
    {
        return array_filter($plain->inside, fn ($op) => $op['kind'] === 'http' || ($op['kind'] === 'dispatch' && ! $op['after']));
    }

    private static function stopsTheLoop(array $job, Simulator $plain): ?array
    {
        foreach ($plain->walked as [$op, $perItem]) {
            if ($op['kind'] === 'http' && $op['writes'] && $perItem && $job['load']['waiting'] > 1 && in_array($op['id'], $plain->escapes, true)) {
                return $op;
            }
        }

        return null;
    }
}
