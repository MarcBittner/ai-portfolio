<?php

declare(strict_types=1);

namespace Review\Domain;

final class Change
{
    /** @param list<ChangedFile> $files */
    public function __construct(
        public readonly string $author,
        public readonly string $specLink,
        public readonly string $reviewer,
        public readonly array $files,
    ) {}

    public function writtenByAgent(): bool
    {
        return 'agent' === $this->author;
    }

    /** @return list<ChangedFile> */
    public function inLayer(string ...$layers): array
    {
        return array_values(array_filter($this->files, static fn (ChangedFile $f) => \in_array($f->layer(), $layers, true)));
    }
}
