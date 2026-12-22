<?php

declare(strict_types=1);

namespace Matcher;

final class Money
{
    public static function cents(string $s): ?int
    {
        $s = str_replace([',', '$', ' '], '', trim($s));
        return preg_match('/^-?\d{1,9}(\.\d{1,2})?$/', $s) ? (int) round(((float) $s) * 100) : null;
    }

    public static function format(int $cents): string
    {
        return number_format($cents / 100, 2, '.', '');
    }
}
