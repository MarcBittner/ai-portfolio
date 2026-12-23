<?php

namespace App\Entity;

enum Stage: string
{
    case Design = 'design';
    case Build = 'build';
    case Test = 'test';
    case Deploy = 'deploy';
    case Live = 'live';

    public function label(): string
    {
        return ucfirst($this->value);
    }

    public function next(): ?self
    {
        return self::cases()[array_search($this, self::cases(), true) + 1] ?? null;
    }
}
