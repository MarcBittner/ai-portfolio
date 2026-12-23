<?php

declare(strict_types=1);

namespace Review\Domain;

final class Finding
{
    public function __construct(
        public readonly string $rule,
        public readonly string $area,
        public readonly Severity $severity,
        public readonly string $title,
        public readonly string $why,
        public readonly string $agentInstruction,
        public readonly ?string $file = null,
        public readonly ?int $line = null,
    ) {}
}
