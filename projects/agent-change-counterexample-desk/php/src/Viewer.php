<?php

declare(strict_types=1);

namespace Desk;

final readonly class Viewer
{
    public function __construct(public int $companyId)
    {
    }
}
