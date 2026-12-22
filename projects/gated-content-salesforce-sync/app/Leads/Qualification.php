<?php

namespace App\Leads;

/** A sponsor pays for readers in government and education; anyone may read, only these count. */
class Qualification
{
    public const ORG_TYPES = ['State government', 'Local government', 'K-12 education', 'Higher education', 'Private company'];

    public static function counts(string $orgType): bool
    {
        return $orgType !== 'Private company' && in_array($orgType, self::ORG_TYPES, true);
    }
}
