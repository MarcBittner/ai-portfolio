<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

use Review\Domain\Change;
use Review\Domain\Finding;

interface Rule
{
    public function name(): string;

    /** @return list<Finding> */
    public function check(Change $change): array;
}
