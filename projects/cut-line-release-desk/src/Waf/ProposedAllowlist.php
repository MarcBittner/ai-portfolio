<?php

declare(strict_types=1);

namespace Desk\Waf;

/** The change as the coding agent wrote it. It is kept wrong on purpose: the release checks must catch it. */
final class ProposedAllowlist
{
    /** @param list<string> $allowed */
    public static function allows(string $ip, array $allowed): bool
    {
        foreach ($allowed as $entry) {
            if (str_starts_with($ip, $entry)) {
                return true;
            }
        }

        return false;
    }
}
