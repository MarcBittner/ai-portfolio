<?php

declare(strict_types=1);

namespace StockPush;

use Random\Engine\Xoshiro256StarStar;
use Random\Randomizer;

/** Plays one hour of buyers against three ways of sending stock numbers. The buyers are the same for all three. */
final class Hour
{
    public const RULES = ['planner', 'buffer', 'full'];
    public const MINUTES = 60;
    /** Buyers an hour. More would not fit in the memory of the server. */
    public const MOST = 20_000;

    private readonly Planner $planner;

    public function __construct(private readonly Input $in, private readonly Settings $set)
    {
        if (array_sum(array_column($in->listings, 'rate')) * $set->pace > self::MOST) {
            throw new BadInput('These listings bring more than ' . number_format(self::MOST) . ' buyers an hour. Lower sales_per_hour or the number of buyers.');
        }
        $this->planner = new Planner($in, $set->penalty);
    }

    /** @return array{rules:array<string,array<string,mixed>>,plan:array<string,mixed>,away:array<string|int,int>} */
    public function run(int $seed, int $until): array
    {
        $rules = $this->play($this->buyers($seed), $until);
        $now = $rules['planner'];
        $away = $this->away($until);
        return ['rules' => $rules, 'plan' => $this->planner->plan($now['stock'], $now['known'], $away), 'away' => $away];
    }

    /**
     * @param list<list<int>> $buyers the listing each buyer opens, minute by minute
     * @return array<string,array<string,mixed>>
     */
    public function play(array $buyers, int $until): array
    {
        $out = [];
        foreach (self::RULES as $rule) {
            $out[$rule] = $this->one($rule, $buyers, $until);
        }
        return $out;
    }

    /** @return array<string,mixed> averages over many hours of different buyers, as many as fit in the time */
    public function many(int $hours, float $seconds = 8): array
    {
        $end = microtime(true) + $seconds;
        $sum = array_fill_keys(self::RULES, ['cancelled' => 0, 'missed' => 0, 'sold' => 0, 'score' => 0]);
        $wins = array_fill_keys(['buffer', 'full'], ['better' => 0, 'same' => 0, 'worse' => 0]);
        for ($n = 0; $n < $hours && ($n === 0 || microtime(true) < $end); $n++) {
            $played = $this->play($this->buyers($n + 1), self::MINUTES);
            foreach (self::RULES as $rule) {
                foreach (array_keys($sum[$rule]) as $what) {
                    $sum[$rule][$what] += $played[$rule][$what];
                }
            }
            foreach (array_keys($wins) as $rule) {
                $wins[$rule][['better', 'same', 'worse'][1 + ($played[$rule]['score'] <=> $played['planner']['score'])]]++;
            }
        }
        $mean = array_map(static fn (array $s): array => array_map(static fn (int|float $v): float => round($v / $n, 1), $s), $sum);
        return [...$mean, 'hours' => $n, 'wins' => $wins];
    }

    /** @return list<list<int>> */
    private function buyers(int $seed): array
    {
        $random = new Randomizer(new Xoshiro256StarStar($seed));
        $out = [];
        for ($t = 0; $t < self::MINUTES; $t++) {
            $minute = [];
            foreach ($this->in->listings as $i => $listing) {
                // Gaps between buyers are drawn one after another until the minute is over.
                $left = $listing['rate'] * $this->set->pace / 60;
                while ($left > 0 && ($left += log(1 - $random->nextFloat())) > 0) {
                    $minute[] = $i;
                }
            }
            $out[] = $random->shuffleArray($minute);
        }
        return $out;
    }

    /** @return array<string|int,int> */
    private function away(int $minute): array
    {
        $s = $this->set;
        return $s->outage !== '' && $minute > $s->from && $minute < $s->to ? [$s->outage => $minute - $s->from] : [];
    }

    /**
     * @param list<list<int>> $buyers
     * @return array<string,mixed>
     */
    private function one(string $rule, array $buyers, int $until): array
    {
        $in = $this->in;
        $s = $this->set;
        $stock = $in->stock;
        $shown = array_column($in->listings, 'shown');
        // What each listing shows or will show once a number on its way arrives.
        $known = $shown;
        $travel = $queue = $events = [];
        $sentAt = array_fill(0, count($shown), null);
        $sold = $cancelled = $missed = $units = 0;
        for ($t = 0; $t < $until; $t++) {
            $picked = $rule === 'planner'
                ? $this->picked($stock, $known, $this->away($t))
                : $this->firstChanged($queue, $stock, $known, $t, $rule === 'buffer' ? $s->buffer : 0);
            foreach ($picked as $i => $number) {
                $channel = $in->listings[$i]['channel'];
                if ($channel === $s->outage && $t >= $s->from && $t < $s->to) {
                    continue;
                }
                $known[$i] = $number;
                $travel[$t + $in->channels[$channel]['delay']][$i] = $number;
                $sentAt[$i] = $t;
                unset($queue[$i]);
            }
            foreach ($travel[$t] ?? [] as $i => $number) {
                $shown[$i] = $number;
            }
            unset($travel[$t]);
            foreach ($buyers[$t] as $i) {
                $product = $in->listings[$i]['product'];
                $real = Planner::real($in, $stock, $product);
                if ($shown[$i] === 0) {
                    $missed += $real > 0 ? 1 : 0;
                    continue;
                }
                $shown[$i]--;
                // The order arrives here, so the seller knows the channel took one off, unless a number is on its way.
                $known[$i] = $this->onItsWay($travel, $i) ? $known[$i] : $shown[$i];
                if ($real === 0) {
                    $cancelled++;
                    $events[] = ['minute' => $t, 'listing' => $i, 'left' => $shown[$i], 'sent' => $sentAt[$i]];
                    continue;
                }
                $sold++;
                foreach ($in->products[$product] as $part => $quantity) {
                    $stock[$part] -= $quantity;
                    $units += $quantity;
                }
            }
        }
        return compact('stock', 'shown', 'known', 'sold', 'units', 'cancelled', 'missed', 'events')
            + ['score' => $sold - $cancelled * $s->penalty];
    }

    /** @param array<int,array<int,int>> $travel */
    private function onItsWay(array $travel, int $i): bool
    {
        foreach ($travel as $numbers) {
            if (isset($numbers[$i])) {
                return true;
            }
        }
        return false;
    }

    /**
     * @param array<string|int,int> $stock
     * @param list<int> $known
     * @param array<string|int,int> $away
     * @return array<int,int>
     */
    private function picked(array $stock, array $known, array $away): array
    {
        $plan = $this->planner->plan($stock, $known, $away);
        $out = [];
        foreach ($plan['now'] as $listings) {
            foreach ($listings as $i) {
                $out[$i] = $plan['rows'][$i]['send'];
            }
        }
        return $out;
    }

    /**
     * The usual queue: a listing joins when its number is out of date, leaves in that order, and carries the newest number.
     *
     * @param array<int,int> $queue listing => minute it joined
     * @param array<string|int,int> $stock
     * @param list<int> $known
     * @return array<int,int>
     */
    private function firstChanged(array &$queue, array $stock, array $known, int $t, int $buffer): array
    {
        $want = $out = $used = [];
        foreach ($this->in->listings as $i => $listing) {
            $want[$i] = max(0, Planner::real($this->in, $stock, $listing['product']) - $buffer);
            if ($want[$i] === $known[$i]) {
                unset($queue[$i]);
            } else {
                $queue[$i] ??= $t;
            }
        }
        foreach (array_keys($queue) as $i) {
            $channel = $this->in->listings[$i]['channel'];
            $used[$channel] ??= 0;
            if ($used[$channel]++ < $this->in->channels[$channel]['perMinute']) {
                $out[$i] = $want[$i];
            }
        }
        return $out;
    }
}
