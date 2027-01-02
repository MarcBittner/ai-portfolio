<?php

namespace LeadMatching;

/** Turns the scorer's pairs of request numbers into the lines the page shows. */
final class Explain
{
    private const THING = ['email' => 'email', 'phone' => 'phone number'];

    private static function name(array $r): string
    {
        return "{$r['first_name']} {$r['last_name']}";
    }

    private static function day(array $r): string
    {
        return gmdate('l', strtotime($r['at'] . ' UTC'));
    }

    private static function card(array $r): array
    {
        return ['name' => self::name($r), 'day' => self::day($r), 'email' => trim($r['email']), 'phone' => $r['phone'],
            'street' => $r['street'], 'wearer' => $r['wearer'] === '' ? '' : $r['wearer']];
    }

    private static function shared(array $a, array $b): string
    {
        $out = [];
        foreach (self::THING as $field => $word) {
            if (PersonMatcher::shares($field, $a, $b)) {
                $out[] = $word;
            }
        }
        return implode(' and ', $out);
    }

    public static function none(array $lost, array $winner): array
    {
        $shared = self::shared($lost, $winner);
        $with = $shared === '' ? 'a request that shares details with this one' : "the same $shared";
        $name = self::name($lost);
        if (self::name($lost) === self::name($winner) && $lost['wearer'] !== '') {
            $text = "$name asked for a call about {$lost['wearer']} on " . self::day($lost) . '. On ' . self::day($winner)
                . " $name asked about {$winner['wearer']} with $with, so the first request was written over. Nobody calls about {$lost['wearer']}.";
            $title = "Nobody calls about {$lost['wearer']}";
        } else {
            $relation = isset($winner['truth']['relation']) && ($winner['truth']['kind'] ?? '') === ($lost['truth']['kind'] ?? '')
                && $winner['last_name'] === $lost['last_name'] ? ", the {$winner['truth']['relation']}," : '';
            $text = "$name asked on " . self::day($lost) . '. ' . self::name($winner) . "$relation used $with on " . self::day($winner)
                . ', so the entry now says ' . rtrim(self::name($winner), '.') . ' and nobody calls ' . rtrim($name, '.') . '.';
            $title = "Nobody calls $name";
        }
        return ['title' => $title, 'text' => $text, 'a' => self::card($lost), 'b' => self::card($winner)];
    }

    public static function two(string $rule, array $a, array $b): array
    {
        $why = match (true) {
            $rule === 'email' => 'The two emails differ' . (PersonMatcher::shares('phone', $a, $b) ? ', and this rule does not look at the phone.' : '.'),
            $rule === 'phone' => 'The two phone numbers differ' . (PersonMatcher::shares('email', $a, $b) ? ', and this rule does not look at the email.' : '.'),
            self::shared($a, $b) === '' => 'Neither the email nor the phone is the same.',
            $rule === 'name' => PersonMatcher::compare($a, $b)[1],
            default => 'The two requests were kept apart.',
        };
        $who = self::name($a);
        if ($b['wearer'] !== '' && stripos($a['first_name'], $b['wearer']) === 0) {
            $why = self::name($b) . " asked for {$a['first_name']}, who had asked already. "
                . ($rule === 'name' ? 'This rule compares who is asking, and the first names differ.' : $why);
        }
        return ['title' => "Two calls about $who", 'text' => $why, 'a' => self::card($a), 'b' => self::card($b)];
    }

    public static function colleague(array $new, array $old, string $why): array
    {
        return ['title' => self::name($new) . ' may be ' . self::name($old), 'text' => "$why Both stay on the list until a colleague has looked.",
            'a' => self::card($old), 'b' => self::card($new)];
    }
}
