<?php

namespace App\Review;

/** How a walk through the steps ends early. */
final class Signal extends \Exception
{
    public const KILLED = 'killed';

    public const THROWN = 'throw';

    public const RETURNED = 'return';

    public const NEXT = 'item';

    public function __construct(public readonly string $kind)
    {
        parent::__construct($kind);
    }
}
