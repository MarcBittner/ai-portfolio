<?php

namespace App\Review;

use Illuminate\Support\Str;

/** Puts what the simulator counted into words, and says whether the change may be merged. */
final class Review
{
    /** @return array{jobs: list<array>, verdict: string, brief: string} */
    public static function of(string $code, Facts $facts): array
    {
        $jobs = array_map(fn ($job) => self::job($job, $facts), Reader::jobs($code));
        $safe = array_column(array_filter($jobs, fn ($j) => $j['verdict'] !== 'stop'), 'name');
        foreach ($jobs as &$job) {
            // Queueing a job twice does no harm when that job may run twice.
            $keep = array_filter($job['findings'], fn ($f) => $f['id'] !== 'dispatch_twice' || ! in_array($f['target'], $safe, true));
            $job['findings'] = array_values($keep);
            $job['verdict'] = self::verdict($job['findings']);
            foreach ($job['effects'] as &$e) {
                $e['harmless'] = $e['kind'] === 'dispatch' && in_array($e['target'], $safe, true);
            }
            unset($e);
        }
        unset($job);
        $verdict = collect(['stop', 'fix', 'go'])->first(fn ($v) => in_array($v, array_column($jobs, 'verdict'), true));

        return ['jobs' => $jobs, 'verdict' => $verdict, 'brief' => Brief::write($jobs, $facts)];
    }

    private static function verdict(array $findings): string
    {
        $levels = array_column($findings, 'severity');

        return in_array('stop', $levels, true) ? 'stop' : (in_array('fix', $levels, true) ? 'fix' : 'go');
    }

    private static function job(array $job, Facts $facts): array
    {
        $plain = Simulator::plain($job['tree'], $facts);
        $effects = [];
        foreach ($plain->events as $op) {
            if (in_array($op['kind'], ['http', 'insert', 'mail', 'dispatch'], true) && $plain->count($op['id']) > 0) {
                $effects[$op['id']] = $op;
            }
        }
        $query = (bool) array_filter($plain->loops, fn ($l) => ! empty($l['source']) && ! $l['inner']);
        $tries = $job['tries'] ?? $facts->tries;
        $again = $tries !== 1 || $query;
        $pick = fn (array $run) => ['counts' => array_map(fn ($op) => $run[0][$op['id']] ?? 0, array_values($effects)), 'runs' => $run[1]];

        $scenarios = [];
        foreach ($plain->events as $n => $op) {
            $scenarios[] = ['kind' => 'kill', 'after' => $n, 'line' => $op['line'], 'step' => $op['label'],
                ...$pick(Simulator::broken($job['tree'], $facts, 'kill', $n, $again))];
        }
        foreach ($plain->events as $n => $op) {
            if ($op['kind'] === 'http') {
                $scenarios[] = ['kind' => 'refuse', 'after' => $n, 'line' => $op['line'], 'step' => $op['label'],
                    ...$pick(Simulator::broken($job['tree'], $facts, 'refuse', $n, $again))];
            }
        }
        if ($effects) {
            $worst = null;
            foreach ($job['exclusive'] ? [] : $plain->events as $n => $op) {
                $run = $pick(Simulator::together($job['tree'], $facts, $n));
                if ($worst === null || array_sum($run['counts']) > array_sum($worst['counts'])) {
                    $worst = [...$run, 'line' => $op['line'], 'step' => $op['label'], 'at' => $n];
                }
            }
            $worst ??= ['counts' => array_fill(0, count($effects), 1), 'runs' => [], 'line' => $job['line'], 'step' => 'the lock', 'at' => 1];
            $scenarios[] = ['kind' => 'two', 'after' => 1] + $worst;
        }

        $out = [
            'name' => $job['name'], 'line' => $job['line'], 'tries' => $tries, 'again' => $again,
            'effects' => array_values(array_map(fn ($op) => ['label' => $op['label'], 'line' => $op['line'], 'kind' => $op['kind'], 'target' => $op['target'] ?? null], $effects)),
            'scenarios' => $scenarios,
            'load' => self::load($plain, $job, $facts),
            'assumed' => array_keys($plain->assumed),
            'not_read' => $job['not_read'],
        ];
        $out['findings'] = Findings::of($out, $plain, $facts);
        $out['verdict'] = self::verdict($out['findings']);

        return $out;
    }

    private static function load(Simulator $plain, array $job, Facts $facts): array
    {
        $loop = collect($plain->loops)->first(fn ($l) => ! $l['inner']);
        $source = $loop['source'] ?? null;
        $items = $loop ? min($facts->items, $source['limit'] ?? PHP_INT_MAX) : 1;
        $once = $each = ['queries' => 0, 'calls' => 0];
        foreach ($plain->walked as [$op, $perItem, $inner]) {
            $what = match ($op['kind']) {
                'http' => 'calls',
                'read', 'insert', 'write', 'dispatch' => 'queries',
                default => null,
            };
            if ($what) {
                $times = $facts->inner ** $inner;
                $perItem ? $each[$what] += $times : $once[$what] += $times;
            }
        }
        if ($source['paged'] ?? null) {
            $once['queries'] += (int) ceil($items / max(1, $source['page'])) - 1;
        }
        $ms = fn ($n) => $n['queries'] * $facts->queryMs + $n['calls'] * $facts->httpMs;
        $timeout = $job['timeout'] ?? $facts->timeout;
        $total = $ms($once) + $items * $ms($each);
        $late = $total > $timeout * 1000;

        return [
            'items' => $items, 'loops' => (bool) $loop, 'queries' => $once['queries'] + $items * $each['queries'],
            'calls' => $once['calls'] + $items * $each['calls'], 'perItemQueries' => $each['queries'], 'perItemMs' => $ms($each),
            'ms' => $total, 'timeout' => $timeout,
            'killedAt' => $late && $loop && $ms($each) ? max(1, intdiv(max(0, $timeout * 1000 - $ms($once)), $ms($each)) + 1) : null,
            'late' => $late,
        ];
    }

    public static function seconds(int $ms): string
    {
        return $ms < 1000 ? "$ms ms" : ($ms < 180_000 ? round($ms / 1000, 1).' s' : round($ms / 60_000, 1).' min');
    }

    public static function plural(int $n, string $word): string
    {
        return number_format($n).' '.Str::plural($word, $n);
    }
}
