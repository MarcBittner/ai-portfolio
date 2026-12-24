<?php

namespace App\Review;

use Closure;
use Illuminate\Support\Str;

/**
 * Walks the steps of one job for one order, breaks the run at a chosen point, runs the job again
 * and counts how often each effect reached the outside.
 */
final class Simulator
{
    /** What the database holds for this one order. Unknown columns are missing. */
    private array $fields = [];

    /** @var array<string, int> rows written per table */
    private array $rows = [];

    /** @var array<int, true> */
    private array $keys = [];

    /** @var array<int, int> effect => how often it happened */
    private array $counts = [];

    /** @var array<int, array> */
    public array $events = [];

    /** @var list<array{array, bool, int}> every operation of the first run, whether it ran once per item, and how many inner loops deep */
    public array $walked = [];

    /** @var array<int, array> */
    public array $loops = [];

    /** @var array<string, true> */
    public array $assumed = [];

    /** @var list<array{line: int, text: string, state: string}> what happened, for the reader */
    private array $story = [];

    /** @var list<array> operations that ran while a transaction was open */
    public array $inside = [];

    /** @var list<int> calls whose refusal ends the whole run */
    public array $escapes = [];

    private int $open = 0;

    private array $memory = [];

    private array $claimed = [];

    private array $answered = [];

    private int $event = 0;

    private bool $perItem = false;

    private int $innerDepth = 0;

    private function __construct(private readonly array $tree, private readonly Facts $facts, private readonly ?string $break = null, private readonly int $at = 0, private ?Closure $before = null) {}

    /** One undisturbed run. */
    public static function plain(array $tree, Facts $facts): self
    {
        $s = new self($tree, $facts);
        $s->run();
        foreach ($s->events as $n => $op) {
            if ($op['kind'] === 'http') {
                $refused = new self($tree, $facts, 'refuse', $n);
                if ($refused->run() === Signal::THROWN) {
                    $s->escapes[] = $op['id'];
                }
            }
        }

        return $s;
    }

    /**
     * @param  'kill'|'refuse'  $how
     * @return array{array<int, int>, list<list<array>>} counts, and the story of each run
     */
    public static function broken(array $tree, Facts $facts, string $how, int $at, bool $again): array
    {
        $first = new self($tree, $facts, $how, $at);
        $first->run();

        if (! $again) {
            return [$first->counts, [$first->story]];
        }
        $next = new self($tree, $facts);
        $next->take($first);
        $next->run();

        return [$next->counts, [$first->story, $next->story]];
    }

    /**
     * A second worker does the whole job while the first one waits just before step $at.
     *
     * @return array{array<int, int>, list<list<array>>}
     */
    public static function together(array $tree, Facts $facts, int $at): array
    {
        $first = new self($tree, $facts, 'two', $at);
        $second = new self($tree, $facts);
        $first->before = function () use ($first, $second) {
            $first->tell(0, 'waits while the second worker does the whole job', 'wait');
            $second->take($first);
            $second->run();
            $first->take($second);
        };
        $first->run();

        return [$first->counts, [$first->story, $second->story]];
    }

    public function count(int $op): int
    {
        return $this->counts[$op] ?? 0;
    }

    /** Go on from the database and the outside world another run left behind. */
    private function take(self $other): void
    {
        [$this->fields, $this->rows, $this->keys, $this->counts] = [$other->fields, $other->rows, $other->keys, $other->counts];
    }

    private function tell(int $line, string $text, string $state): void
    {
        $this->story[] = compact('line', 'text', 'state');
    }

    /** @return ?string how the run ended, null when it got to the end */
    private function run(): ?string
    {
        $this->memory = $this->fields;
        try {
            $this->walk($this->tree);
        } catch (Signal $s) {
            if ($s->kind === Signal::THROWN) {
                $this->tell(0, 'the job stops with an exception', 'broken');
            }

            return $s->kind;
        }
        if (! $this->events) {
            $this->tell(0, 'finds nothing left to do for this order', 'skip');
        }

        return null;
    }

    private function walk(array $nodes): void
    {
        foreach ($nodes as $node) {
            match ($node[0]) {
                'op' => $this->op($node[1]),
                'if' => $this->branch($node),
                'try' => $this->attempt($node),
                'tx' => $this->transaction($node),
                'fn' => $this->until(Signal::RETURNED, $node[1]),
                'loop' => $this->loop($node),
                'exit' => throw new Signal($node[1]),
                'need' => $this->need($node[1]),
            };
        }
    }

    private function until(string $kind, array $nodes): void
    {
        try {
            $this->walk($nodes);
        } catch (Signal $s) {
            if ($s->kind !== $kind) {
                throw $s;
            }
        }
    }

    private function need(int $op): void
    {
        if (($this->answered[$op] ?? true) === false) {
            throw new Signal(Signal::THROWN);
        }
    }

    private function branch(array $node): void
    {
        [, $pred, $then, $else] = $node;
        $yes = $this->holds($pred);
        if ($yes === null) {
            // Not decidable from the code: take the way that goes on working.
            $last = $then ? end($then) : null;
            $yes = ! ($last && $last[0] === 'exit');
            foreach ($this->unknown($pred) as $text) {
                $this->assumed[$text.($yes ? ' is true' : ' is false')] = true;
            }
        }
        $this->walk($yes ? $then : $else);
    }

    private function unknown(array $p): array
    {
        return match ($p[0]) {
            '?' => [$p[1]],
            'not' => $this->unknown($p[1]),
            'and', 'or' => [...$this->unknown($p[1]), ...$this->unknown($p[2])],
            default => [],
        };
    }

    private function holds(array $p, ?array $fields = null): ?bool
    {
        $fields ??= $this->memory;
        switch ($p[0]) {
            case 'eq':
                return isset($fields[$p[1]]) ? $fields[$p[1]] === $p[2] : null;
            case 'set':
                return isset($fields[$p[1]]) ? ! in_array(strtolower($fields[$p[1]]), ['null', 'false', '0', "''"], true) : null;
            case 'exists':
                return ($this->rows[$p[1]] ?? 0) > 0;
            case 'claimed':
                return $this->claimed[$p[1]] ?? null;
            case 'ok':
                return $this->answered[$p[1]] ?? null;
            case 'not':
                $v = $this->holds($p[1], $fields);

                return $v === null ? null : ! $v;
            case 'and':
                [$a, $b] = [$this->holds($p[1], $fields), $this->holds($p[2], $fields)];

                return $a === false || $b === false ? false : ($a === null || $b === null ? null : true);
            case 'or':
                [$a, $b] = [$this->holds($p[1], $fields), $this->holds($p[2], $fields)];

                return $a === true || $b === true ? true : ($a === null || $b === null ? null : false);
            default:
                return null;
        }
    }

    private function attempt(array $node): void
    {
        try {
            $this->walk($node[1]);
        } catch (Signal $s) {
            if ($s->kind !== Signal::THROWN) {
                throw $s;
            }
            $this->walk($node[2]);
        }
    }

    private function transaction(array $node): void
    {
        $saved = [$this->fields, $this->rows, $this->keys, $this->counts];
        $this->open++;
        try {
            $this->walk($node[1]);
            $this->event($node[2][1]);
        } catch (Signal $s) {
            if ($s->kind === Signal::KILLED && $this->event > 0 && end($this->events)['kind'] === 'commit') {
                throw $s;
            }
            $this->tell(0, 'the transaction is rolled back: its rows are gone, its calls are not', 'undone');
            // Rows go back. A call or a mail that left the house does not.
            $kept = $this->counts;
            [$this->fields, $this->rows, $this->keys, $this->counts] = $saved;
            foreach ($this->events as $op) {
                if ($op['kind'] !== 'insert' && isset($kept[$op['id']])) {
                    $this->counts[$op['id']] = $kept[$op['id']];
                }
            }
            throw $s;
        } finally {
            $this->open--;
        }
    }

    private function loop(array $node): void
    {
        [, $guards, $body, $meta] = $node;
        foreach ($guards as $g) {
            $this->suppose($g);
            if ($this->holds($g, $this->fields) === false) {
                return;
            }
        }
        $this->loops[$meta['line']] = $meta;
        $outer = $this->perItem;
        if ($meta['inner']) {
            $this->innerDepth++;
        } else {
            $this->perItem = true;
        }
        try {
            $this->until(Signal::NEXT, $body);
        } finally {
            $this->perItem = $outer;
            $this->innerDepth -= $meta['inner'] ? 1 : 0;
        }
    }

    /** The order was picked by this filter, so its columns must have matched at the start. */
    private function suppose(array $g): void
    {
        [$field, $value] = match (true) {
            $g[0] === 'eq' => [$g[1], $g[2]],
            $g[0] === 'set' => [$g[1], 'something'],
            $g[0] === 'not' && $g[1][0] === 'set' => [$g[1][1], 'null'],
            default => [null, null],
        };
        if ($field && ! isset($this->fields[$field])) {
            $this->fields[$field] = $this->memory[$field] = $value;
        }
    }

    private function op(array $op): void
    {
        $this->walked[] = [$op, $this->perItem, $this->innerDepth];
        if ($this->open) {
            $this->inside[] = $op;
        }
        switch ($op['kind']) {
            case 'read':
                if (! empty($op['reload'])) {
                    $this->memory = $this->fields;
                }

                return;
            case 'http':
                $this->http($op);

                return;
            case 'insert':
                $this->insert($op);

                return;
            case 'write':
                $this->event($op, function () use ($op) {
                    foreach ($op['claim'] as $g) {
                        if ($this->holds($g, $this->fields) === false) {
                            $this->claimed[$op['id']] = false;
                            $this->tell($op['line'], $op['label'].' changes nothing, the order is taken', 'skip');

                            return;
                        }
                    }
                    $this->claimed[$op['id']] = true;
                    $this->tell($op['line'], $op['label'].($op['sets'] ? ': '.implode(', ', array_map(fn ($c, $v) => "$c = ".Str::limit($v, 24), array_keys($op['sets']), $op['sets'])) : ''), 'row');
                    foreach ($op['sets'] as $column => $value) {
                        $this->fields[$op['table'].'.'.$column] = $this->memory[$op['table'].'.'.$column] = $value;
                    }
                });

                return;
            default:
                $this->event($op, fn () => $this->add($op));
        }
    }

    private function add(array $op): void
    {
        $this->counts[$op['id']] = ($this->counts[$op['id']] ?? 0) + 1;
        $this->tell($op['line'], $op['label'], $op['kind'] === 'commit' ? 'row' : 'effect');
    }

    private function http(array $op): void
    {
        if (! $op['writes']) {
            $this->answered[$op['id']] = true;

            return;
        }
        $this->event($op, function () use ($op) {
            $refused = $this->break === 'refuse' && $this->event === $this->at;
            $this->answered[$op['id']] = ! $refused;
            // The other side answers a known key with the first result.
            if ($refused) {
                $this->tell($op['line'], $op['label'].' is refused', 'broken');
            } elseif ($op['key'] === 'stable' && $this->count($op['id']) > 0) {
                $this->tell($op['line'], $op['label'].': same key, the other side answers with the first result', 'skip');
            } else {
                $this->add($op);
            }
        });
        if (isset($op['need'])) {
            $this->need($op['id']);
        }
    }

    private function insert(array $op): void
    {
        $known = fn () => $op['keyed'] && isset($this->keys[$op['id']]);
        if ($op['checks'] && $known()) {
            $this->tell($op['line'], $op['label'].': the row is already there', 'skip');

            return;
        }
        $this->event($op, function () use ($op, $known) {
            if (! $op['keyed'] && isset($this->keys[$op['id']]) && $this->facts->unique($op['table'], $op['columns'])) {
                $this->tell($op['line'], $op['label'].' is refused by the unique index', 'broken');

                throw new Signal(Signal::THROWN);
            }
            if ($known() && $this->facts->unique($op['table'], $op['columns'])) {
                $this->tell($op['line'], $op['label'].': stopped by the unique index', 'skip');

                return;
            }
            $this->keys[$op['id']] = true;
            $this->rows[$op['table']] = ($this->rows[$op['table']] ?? 0) + (empty($op['change']) ? 1 : 0);
            $this->add($op);
        });
    }

    /** Something the outside can see. Runs may be broken right before or right after it. */
    private function event(array $op, ?Closure $do = null): void
    {
        $this->event++;
        if ($this->break === 'two' && $this->event === $this->at) {
            ($this->before)();
        }
        $this->events[$this->event] = $op;
        $do && $do();
        if ($this->break === 'kill' && $this->event === $this->at) {
            $this->tell($op['line'], 'the worker dies', 'broken');
            throw new Signal(Signal::KILLED);
        }
    }
}
