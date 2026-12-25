<?php

declare(strict_types=1);

namespace StockPush;

/**
 * Decides what number each listing should show and which listings are corrected first.
 *
 * A listing keeps back what the other listings are likely to sell from the same parts before it can be corrected again.
 */
final class Planner
{
    /** Listings whose parts run out within so many minutes compete for the next updates. */
    private const SOON = 15;

    /**
     * Showing one unit more pays off when it can be shipped with at least this chance. The penalty is what a
     * cancelled order costs, counted in shipped orders.
     */
    private readonly float $level;
    /** @var array<string|int,list<array{int,int}>> part => [listing, quantity] */
    private array $users = [];

    public function __construct(private readonly Input $in, private readonly float $penalty)
    {
        $this->level = $penalty / ($penalty + 1);
        foreach ($in->listings as $i => $listing) {
            foreach ($in->products[$listing['product']] as $part => $quantity) {
                $this->users[$part][] = [$i, $quantity];
            }
        }
    }

    /** @param array<string|int,int> $stock */
    public static function real(Input $in, array $stock, string $product): int
    {
        $most = PHP_INT_MAX;
        foreach ($in->products[$product] as $part => $quantity) {
            $most = min($most, intdiv($stock[$part], $quantity));
        }
        return $most;
    }

    /**
     * @param array<string|int,int> $stock
     * @param list<int> $shown what each listing shows, or will show once a number on its way arrives
     * @param array<string|int,int> $away channels that refuse updates => for how many minutes already
     * @return array{rows:list<array<string,mixed>>,order:array<string|int,list<int>>,now:array<string|int,list<int>>}
     */
    public function plan(array $stock, array $shown, array $away): array
    {
        $wait = $this->waits($stock, $away);
        $rows = $order = $now = [];
        // The listing that can be corrected soonest gets the last units; the ones after it count on what it will show.
        $turn = array_keys($this->in->listings);
        usort($turn, fn (int $a, int $b): int => $wait[$this->in->listings[$a]['channel']] <=> $wait[$this->in->listings[$b]['channel']]
            ?: $this->in->listings[$b]['rate'] <=> $this->in->listings[$a]['rate']);
        $soon = $shown;
        foreach ($turn as $i) {
            $listing = $this->in->listings[$i];
            $rows[$i] = $row = $this->row($i, $listing, $stock, $soon, $wait[$listing['channel']]);
            $soon[$i] = max($shown[$i], $row['send']);
            if ($row['send'] !== $shown[$i]) {
                $order[$listing['channel']][] = $i;
            }
        }
        ksort($rows);
        foreach ($this->in->channels as $name => $channel) {
            $order[$name] ??= [];
            usort($order[$name], static fn (int $a, int $b): int => $rows[$b]['score'] <=> $rows[$a]['score'] ?: $a <=> $b);
            $now[$name] = isset($away[$name]) ? [] : array_slice($order[$name], 0, $channel['perMinute']);
        }
        return ['rows' => $rows, 'order' => $order, 'now' => $now];
    }

    /**
     * Minutes until a number sent now can be replaced: the channel's delay plus one round over its listings that are
     * short of stock. A channel that is away is expected to stay away as long again.
     *
     * @param array<string|int,int> $stock
     * @param array<string|int,int> $away
     * @return array<string|int,int>
     */
    private function waits(array $stock, array $away): array
    {
        $tight = [];
        foreach ($this->users as $part => $users) {
            $hour = 0.0;
            foreach ($users as [$i, $quantity]) {
                $hour += $this->in->listings[$i]['rate'] * $quantity;
            }
            if ($hour * self::SOON / 60 > $stock[$part]) {
                foreach ($users as [$i]) {
                    $tight[$this->in->listings[$i]['channel']][$i] = true;
                }
            }
        }
        $wait = [];
        foreach ($this->in->channels as $name => $channel) {
            $round = max(1, (int) ceil(count($tight[$name] ?? []) / $channel['perMinute']));
            $wait[$name] = $channel['delay'] + $round + ($away[$name] ?? 0);
        }
        return $wait;
    }

    /**
     * @param array{channel:string,product:string,shown:int,rate:float} $listing
     * @param array<string|int,int> $stock
     * @param list<int> $shown
     * @return array<string,mixed>
     */
    private function row(int $me, array $listing, array $stock, array $shown, int $wait): array
    {
        $delay = $this->in->channels[$listing['channel']]['delay'];
        $send = PHP_INT_MAX;
        $over = $held = $others = 0;
        $tightest = '';
        foreach ($this->in->products[$listing['product']] as $part => $quantity) {
            // The channel's own orders while the number travels: the number that arrives does not know about them.
            // A listing cannot sell more than it shows, so one that shows 0 has none.
            $own = min($listing['rate'] / 60 * $delay, $shown[$me]) * $quantity;
            $elsewhere = 0.0;
            $mine = min($listing['rate'] / 60 * $wait, $shown[$me]) * $quantity;
            foreach ($this->users[$part] as [$i, $each]) {
                if ($i !== $me) {
                    $elsewhere += min($this->in->listings[$i]['rate'] / 60 * $wait, $shown[$i]) * $each;
                }
            }
            $keep = Poisson::atMost($elsewhere + $own, $this->level);
            $free = max(0, intdiv($stock[$part] - $keep, $quantity));
            if ($free < $send) {
                [$send, $held, $others, $tightest] = [$free, $keep, $elsewhere, (string) $part];
            }
            if ($mine > 0) {
                $all = $mine + $elsewhere;
                $over = max($over, Poisson::short($all, $stock[$part]) * $mine / $all / $quantity);
            }
        }
        $over = $send < $shown[$me] ? (float) $over : 0.0;
        $missed = $send > $shown[$me]
            ? min($send - $shown[$me], Poisson::short($listing['rate'] / 60 * $wait, $shown[$me])) : 0.0;
        return [
            'real' => self::real($this->in, $stock, $listing['product']), 'send' => $send, 'wait' => $wait,
            'part' => $tightest, 'others' => $others, 'held' => $held, 'over' => $over, 'missed' => (float) $missed,
            'score' => $over * $this->penalty + $missed,
        ];
    }
}
