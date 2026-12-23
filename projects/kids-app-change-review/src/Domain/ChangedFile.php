<?php

declare(strict_types=1);

namespace Review\Domain;

final class ChangedFile
{
    public function __construct(public readonly string $path, public readonly string $content) {}

    public function layer(): string
    {
        return match (true) {
            str_contains($this->path, 'tests/') || str_ends_with($this->path, 'Test.php') => 'test',
            str_ends_with($this->path, '.php') => 'backend',
            str_ends_with($this->path, '.ts'), str_ends_with($this->path, '.vue') => 'web',
            str_ends_with($this->path, '.swift') => 'ios',
            str_ends_with($this->path, '.kt') => 'android',
            default => 'other',
        };
    }

    public function lineOf(string $needle): int
    {
        $at = strpos($this->content, $needle);

        return false === $at ? 1 : substr_count($this->content, "\n", 0, $at) + 1;
    }
}
