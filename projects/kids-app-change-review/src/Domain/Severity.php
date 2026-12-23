<?php

declare(strict_types=1);

namespace Review\Domain;

enum Severity: string
{
    case Blocker = 'blocker';
    case Warning = 'warning';
}
