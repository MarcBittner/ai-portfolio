<?php

namespace App;

/** The five guards a team can switch on. Settings go from loose to strict. */
final class Guards
{
    public const ALL = [
        'hidden' => [
            'name' => 'Hidden field', 'days' => 0.5, 'settings' => [1],
            'what' => 'Turns away a signup that filled a field people cannot see.',
            'sql' => 's.hidden::int',
        ],
        'fast' => [
            'name' => 'Too fast to be typed', 'days' => 0.5, 'settings' => [2, 3, 5],
            'what' => 'Turns away a form filled in fewer than this many seconds.',
            'sql' => '(s.seconds < 2)::int + (s.seconds < 3)::int + (s.seconds < 5)::int',
        ],
        'network' => [
            'name' => 'Limit for one network', 'days' => 1.0, 'settings' => [20, 10, 5, 3],
            'what' => 'Turns away signups past this many from one network on one form in 10 minutes.',
            'sql' => '(net_n > 20)::int + (net_n > 10)::int + (net_n > 5)::int + (net_n > 3)::int',
        ],
        'surge' => [
            'name' => 'Check when a form surges', 'days' => 2.0, 'settings' => [10, 5, 3],
            'what' => 'Shows a quick check when a form gets this many times its usual hour. Some people leave there.',
            'sql' => '(surge >= 10)::int + (surge >= 5)::int + (surge >= 3)::int',
        ],
        'address' => [
            'name' => 'One address, many forms', 'days' => 3.0, 'settings' => [5, 3],
            'what' => 'Sends no more email once an address was typed into this many forms, of any customer, within an hour.',
            'sql' => '(addr_n >= 5)::int + (addr_n >= 3)::int',
        ],
    ];

    /** How many settings, counted from the strictest, must catch a signup before this setting does. */
    public static function reach(string $guard, ?int $setting): int
    {
        if ($setting === null) {
            return PHP_INT_MAX;
        }
        $settings = self::ALL[$guard]['settings'];
        $at = array_search($setting, $settings, true);
        if ($at === false) {
            throw new \InvalidArgumentException("$guard has no setting $setting");
        }

        return count($settings) - $at;
    }

    /** @return list<array<string, ?int>> every way to set the five guards */
    public static function combinations(): array
    {
        $all = [[]];
        foreach (self::ALL as $key => $guard) {
            $next = [];
            foreach ($all as $made) {
                foreach ([null, ...$guard['settings']] as $setting) {
                    $next[] = [...$made, $key => $setting];
                }
            }
            $all = $next;
        }

        return $all;
    }

    /** @param array<string, ?int> $pick */
    public static function days(array $pick, array $days): float
    {
        return array_sum(array_map(fn ($k) => $pick[$k] === null ? 0 : $days[$k], array_keys($pick)));
    }

    public static function defaultDays(): array
    {
        return array_map(fn ($g) => $g['days'], self::ALL);
    }
}
