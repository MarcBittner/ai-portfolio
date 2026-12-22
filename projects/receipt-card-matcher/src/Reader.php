<?php

declare(strict_types=1);

namespace Matcher;

/** Turns scanned receipt text into fields, and checks any reading against that text. */
final class Reader
{
    /** @return array{merchant:?string,date:?string,total:?int,currency:string} */
    public static function byRules(string $text): array
    {
        $lines = array_values(array_filter(array_map('trim', preg_split('/\R/', $text) ?: [])));
        return [
            'merchant' => $lines[0] ?? null,
            'date' => preg_match('/\b(20\d\d-\d\d-\d\d)\b/', $text, $m) && self::validDate($m[1]) ? $m[1] : null,
            'total' => self::totalLine($text),
            'currency' => preg_match('/\b(EUR|GBP|CAD)\b/', $text, $c) ? $c[1] : 'USD',
        ];
    }

    public static function totalLine(string $text): ?int
    {
        $total = null;
        foreach (preg_split('/\R/', $text) ?: [] as $line) {
            if (preg_match('/^\s*(grand total|total|amount due|amount paid)\b.*?(\d[\d,]*\.\d\d)\s*[A-Z]{0,3}\s*$/i', $line, $m)) {
                $total = Money::cents($m[2]);
            }
        }
        return $total;
    }

    public static function validDate(string $d): bool
    {
        $p = date_create_immutable_from_format('!Y-m-d', $d);
        return $p !== false && $p->format('Y-m-d') === $d;
    }

    /** Problems that stop a reading from being trusted. An empty list means every field is backed by the text. */
    public static function problems(string $text, array $f): array
    {
        $out = [];
        $printed = self::totalLine($text);
        if ($f['total'] === null) {
            $out[] = 'No total was read.';
        } elseif ($printed === null) {
            $out[] = 'The receipt has no readable total line, so ' . Money::format($f['total']) . ' cannot be confirmed.';
        } elseif ($printed !== $f['total']) {
            $out[] = 'The reading says the total is ' . Money::format($f['total']) . ' but the total line on the receipt says ' . Money::format($printed) . '.';
        }
        if ($f['date'] === null || !self::validDate($f['date'])) {
            $out[] = 'No valid date was read.';
        } elseif (!str_contains($text, $f['date'])) {
            $out[] = 'The date ' . $f['date'] . ' is not printed on the receipt.';
        }
        $squashed = self::squash($text);
        if (self::squash((string) $f['merchant']) === '' || !str_contains($squashed, self::squash((string) $f['merchant']))) {
            $out[] = 'The merchant name is not printed on the receipt.';
        }
        return $out;
    }

    public static function squash(string $s): string
    {
        return preg_replace('/[^a-z0-9]/', '', strtolower($s)) ?? '';
    }
}
