<?php

declare(strict_types=1);

namespace Matcher;

final class Matching
{
    public const DATE_WINDOW_DAYS = 3;
    public const TIP_LIMIT = 0.25;

    public static function sameMerchant(string $receipt, string $descriptor): bool
    {
        $word = Reader::squash(preg_split('/\s+/', trim($receipt))[0] ?? '');
        return strlen($word) >= 4 && str_contains(Reader::squash($descriptor), $word);
    }

    private static function days(string $a, string $b): int
    {
        return (int) abs((strtotime($a . ' UTC') - strtotime($b . ' UTC')) / 86400);
    }

    /**
     * @param array $f trusted receipt fields
     * @param array $charges charges with no receipt attached yet
     * @return array{auto:?string,reason:string,candidates:string[]}
     */
    public static function decide(array $f, array $charges): array
    {
        $near = array_values(array_filter($charges, fn ($c) => self::days($c['date'], $f['date']) <= self::DATE_WINDOW_DAYS
            && self::sameMerchant($f['merchant'], $c['merchant'])));
        $ids = fn (array $rows) => array_values(array_column($rows, 'id'));
        $exact = array_values(array_filter($near, fn ($c) => $c['amount'] === $f['total'] && $c['currency'] === $f['currency']));
        if (count($exact) === 1) {
            return ['auto' => $exact[0]['id'], 'reason' => 'Same amount, merchant and date window.', 'candidates' => $ids($exact)];
        }
        if (count($exact) > 1) {
            return ['auto' => null, 'reason' => count($exact) . ' card charges fit this receipt. Pick one.', 'candidates' => $ids($exact)];
        }
        if ($near === []) {
            return ['auto' => null, 'reason' => 'No card charge found. It may have been paid in cash or with a personal card.', 'candidates' => []];
        }
        $c = $near[0];
        if ($c['currency'] !== $f['currency']) {
            $why = "Receipt is in {$f['currency']}, card was billed in {$c['currency']}. Check the exchange rate.";
        } elseif ($c['amount'] > $f['total'] && $c['amount'] <= (int) round($f['total'] * (1 + self::TIP_LIMIT))) {
            $why = 'Card charge is ' . Money::format($c['amount'] - $f['total']) . ' higher than the receipt. Probably a tip added after printing.';
        } else {
            $why = 'Card charge (' . Money::format($c['amount']) . ') and receipt (' . Money::format($f['total']) . ') differ.';
        }
        return ['auto' => null, 'reason' => $why, 'candidates' => $ids($near)];
    }
}
