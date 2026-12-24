<?php

namespace App;

use Illuminate\Support\Facades\DB;

/** Replays signups through every set of guards and picks the one to ship. */
final class Replay
{
    /** @var list<object> signups with the same form, levels and outcome, counted */
    private array $groups;

    /** @var array<string, array> */
    private array $scores = [];

    /** @param array{days: float, complaints: float, bounces: float, giveUp: float, guardDays: array<string, float>} $rules */
    public function __construct(private readonly string $features, private readonly array $rules, private readonly string $where = 'true')
    {
        $levels = implode(', ', array_map(fn ($k) => "l_$k", array_keys(Guards::ALL)));
        $this->groups = DB::select("SELECT form, $levels, outcome, count(*) AS n FROM {$this->features} WHERE {$this->where} GROUP BY form, $levels, outcome");
    }

    /**
     * What a set of guards would have done. `sent` leaves out people nobody can judge who met a check,
     * so the two shares are never flattered.
     *
     * @param  array<string, ?int>  $pick
     */
    public function score(array $pick, ?int $form = null): array
    {
        $key = json_encode([$pick, $form]);
        if (isset($this->scores[$key])) {
            return $this->scores[$key];
        }
        $reach = [];
        foreach ($pick as $guard => $setting) {
            $reach[$guard] = Guards::reach($guard, $setting);
        }
        $got = ['signups' => 0, 'sent' => 0.0, 'confirmed' => 0, 'complained' => 0, 'bounced' => 0, 'lost' => 0.0, 'unknown' => 0];
        foreach ($this->groups as $g) {
            if ($form !== null && $g->form !== $form) {
                continue;
            }
            $got['signups'] += $g->n;
            $real = $g->outcome === 'confirmed';
            if ($real) {
                $got['confirmed'] += $g->n;
            }
            $blocked = $g->l_hidden >= $reach['hidden'] || $g->l_fast >= $reach['fast'] || $g->l_network >= $reach['network'] || $g->l_address >= $reach['address'];
            $gone = $blocked ? 1.0 : ($g->l_surge >= $reach['surge'] ? ($real ? $this->rules['giveUp'] : 1.0) : 0.0);
            $got['sent'] += $g->n * (1 - $gone);
            if ($real) {
                $got['lost'] += $g->n * $gone;
            } elseif ($g->outcome === 'none') {
                $got['unknown'] += $gone ? $g->n : 0;
            } else {
                $got[$g->outcome] += $gone ? 0 : $g->n;
            }
        }
        $got['complaintShare'] = $got['sent'] > 0 ? $got['complained'] / $got['sent'] : 0;
        $got['bounceShare'] = $got['sent'] > 0 ? $got['bounced'] / $got['sent'] : 0;
        $got['ok'] = $got['complaintShare'] <= $this->rules['complaints'] && $got['bounceShare'] <= $this->rules['bounces'];
        $got['days'] = Guards::days($pick, $this->rules['guardDays']);

        return $this->scores[$key] = $got;
    }

    /** How far past its limits a set is; 1 means at the limit. */
    private function excess(array $s): float
    {
        return max($s['complaintShare'] / max($this->rules['complaints'], 1e-6), $s['bounceShare'] / max($this->rules['bounces'], 1e-6), 1);
    }

    /** Inside both limits first; then fewest real people lost, fewest bad emails, fewest days. */
    private function order(array $s): array
    {
        return [round($this->excess($s), 6), round($s['lost'], 4), $s['complained'] + $s['bounced'], $s['days']];
    }

    public function advise(?float $days = null): array
    {
        $days ??= $this->rules['days'];
        $best = null;
        foreach (Guards::combinations() as $pick) {
            if (Guards::days($pick, $this->rules['guardDays']) > $days + 1e-9) {
                continue;
            }
            $order = $this->order($this->score($pick));
            if ($best === null || $order < $best[0]) {
                $best = [$order, $pick];
            }
        }

        return $best[1];
    }

    /** The smallest number of days, above today's, that buys a better answer. */
    public function next(array $advice): ?array
    {
        $now = $this->order($this->score($advice));
        $budgets = array_unique(array_map(fn ($p) => Guards::days($p, $this->rules['guardDays']), Guards::combinations()));
        sort($budgets);
        foreach ($budgets as $days) {
            if ($days <= $this->rules['days'] + 1e-9) {
                continue;
            }
            $pick = $this->advise($days);
            $then = $this->order($this->score($pick));
            // Half a person or a few emails is no reason to ask for more time.
            if ($then[0] < $now[0] || $then[0] === $now[0] && $then[1] <= $now[1] - 1) {
                return ['days' => $days, 'pick' => $pick, 'score' => $this->score($pick)];
            }
        }

        return null;
    }

    /** Why each guard is or is not in the advice, from the same replay. */
    public function reasons(array $advice): array
    {
        $now = $this->score($advice);
        $out = [];
        foreach (Guards::ALL as $key => $guard) {
            if ($advice[$key] !== null) {
                $without = $this->score([...$advice, $key => null]);
                $out[$key] = ['in' => true, 'bad' => $without['complained'] + $without['bounced'] - $now['complained'] - $now['bounced'],
                    'lost' => round($now['lost'] - $without['lost'], 1), 'complaintShare' => $without['complaintShare'], 'bounceShare' => $without['bounceShare'], 'days' => 0];

                continue;
            }
            $with = $this->score([...$advice, $key => $guard['settings'][0]]);
            $out[$key] = ['in' => false, 'setting' => $guard['settings'][0], 'bad' => $now['complained'] + $now['bounced'] - $with['complained'] - $with['bounced'],
                'lost' => round($with['lost'] - $now['lost'], 1), 'complaintShare' => $with['complaintShare'], 'bounceShare' => $with['bounceShare'],
                'days' => $with['days'] - $this->rules['days']];
        }

        return $out;
    }

    /** @return list<int> */
    public function forms(): array
    {
        return array_values(array_unique(array_map(fn ($g) => $g->form, $this->groups)));
    }
}
