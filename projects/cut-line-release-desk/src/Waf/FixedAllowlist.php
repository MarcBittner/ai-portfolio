<?php

declare(strict_types=1);

namespace Desk\Waf;

/** IPv4 addresses and CIDR ranges, matched exactly; anything malformed allows nothing. */
final class FixedAllowlist
{
    /** @param list<string> $allowed */
    public static function allows(string $ip, array $allowed): bool
    {
        $address = ip2long($ip);
        foreach ($allowed as $entry) {
            [$base, $bits] = array_pad(explode('/', $entry, 2), 2, '32');
            $network = ip2long($base);
            if ($address === false || $network === false || !ctype_digit($bits) || (int) $bits < 1 || (int) $bits > 32) {
                continue;
            }
            $mask = -1 << (32 - (int) $bits);
            if (($address & $mask) === ($network & $mask)) {
                return true;
            }
        }

        return false;
    }
}
