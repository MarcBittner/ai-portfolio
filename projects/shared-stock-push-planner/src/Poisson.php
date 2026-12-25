<?php

declare(strict_types=1);

namespace StockPush;

/** Sales that come one by one at a known average pace. Above BIG the normal curve is close enough. */
final class Poisson
{
    private const BIG = 400.0;

    /** The smallest number that sales stay at or below with the given probability. */
    public static function atMost(float $mean, float $level): int
    {
        if ($mean <= 0.0) {
            return 0;
        }
        if ($mean > self::BIG) {
            $low = -8.0;
            $high = 8.0;
            while ($high - $low > 1e-6) {
                $mid = ($low + $high) / 2;
                if (self::below($mid) < $level) {
                    $low = $mid;
                } else {
                    $high = $mid;
                }
            }
            return (int) ceil($mean + $high * sqrt($mean));
        }
        $p = exp(-$mean);
        $sum = $p;
        $n = 0;
        while ($sum < $level && $n < 2000) {
            $p *= $mean / ++$n;
            $sum += $p;
        }
        return $n;
    }

    /** How many sales, on average, go beyond the stock. */
    public static function short(float $mean, int $stock): float
    {
        if ($mean <= 0.0 || $stock > $mean + 8 * sqrt($mean) + 8) {
            return 0.0;
        }
        if ($stock <= 0) {
            return $mean;
        }
        if ($mean > self::BIG) {
            $sd = sqrt($mean);
            $z = ($stock - $mean) / $sd;
            return max(0.0, $sd * (exp(-$z * $z / 2) / sqrt(2 * M_PI) - $z * (1 - self::below($z))));
        }
        $p = exp(-$mean);
        $sum = 0.0;
        for ($n = 0; $n < $stock; $n++) {
            $sum += $p * ($stock - $n);
            $p *= $mean / ($n + 1);
        }
        return max(0.0, $mean - $stock + $sum);
    }

    /** Share of the normal curve below z (Abramowitz and Stegun 26.2.17). */
    private static function below(float $z): float
    {
        $t = 1 / (1 + 0.2316419 * abs($z));
        $tail = exp(-$z * $z / 2) / sqrt(2 * M_PI)
            * $t * (0.319381530 + $t * (-0.356563782 + $t * (1.781477937 + $t * (-1.821255978 + $t * 1.330274429))));
        return $z >= 0 ? 1 - $tail : $tail;
    }
}
