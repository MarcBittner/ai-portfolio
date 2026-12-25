<?php

declare(strict_types=1);

namespace StockPush;

final class Settings
{
    public function __construct(
        public readonly float $penalty = 5,
        public readonly int $buffer = 2,
        public readonly float $pace = 1,
        public readonly string $outage = '',
        public readonly int $from = 10,
        public readonly int $to = 25,
    ) {
    }

    /** @param array<string,mixed> $raw */
    public static function read(array $raw, Input $in): self
    {
        $number = static function (string $name, float $low, float $high, float $usual) use ($raw): float {
            $v = $raw[$name] ?? $usual;
            if (!is_int($v) && !is_float($v) || $v < $low || $v > $high) {
                throw new BadInput("$name: needs a number from $low to $high");
            }
            return (float) $v;
        };
        $outage = $raw['outage'] ?? '';
        if (!is_string($outage) || ($outage !== '' && !isset($in->channels[$outage]))) {
            throw new BadInput('outage: needs the name of a channel');
        }
        return new self($number('penalty', 1, 100, 5), (int) $number('buffer', 0, 1000, 2), $number('pace', 0.25, 4, 1), $outage);
    }
}
