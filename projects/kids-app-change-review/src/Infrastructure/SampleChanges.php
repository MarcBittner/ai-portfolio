<?php

declare(strict_types=1);

namespace Review\Infrastructure;

/** The invented change queue: samples/<id>/change.json, the files as written, and fix/ with the corrected files. */
final class SampleChanges
{
    public function __construct(private readonly string $dir) {}

    /** @return list<array<string, mixed>> */
    public function all(): array
    {
        $changes = [];
        foreach (glob($this->dir.'/*/change.json') ?: [] as $meta) {
            $root = \dirname($meta);
            /** @var array<string, mixed> $change */
            $change = json_decode((string) file_get_contents($meta), true, 8, \JSON_THROW_ON_ERROR);
            /** @var list<string> $paths */
            $paths = $change['paths'];
            $change['files'] = array_map(static fn (string $p) => [
                'path' => $p,
                'content' => (string) file_get_contents($root.'/'.basename($p)),
                'fixed' => is_file($f = $root.'/fix/'.basename($p)) ? (string) file_get_contents($f) : null,
            ], $paths);
            /** @var list<string> $added */
            $added = $change['fixAdds'] ?? [];
            $change['fixAdds'] = array_map(static fn (string $p) => ['path' => $p, 'content' => (string) file_get_contents($root.'/fix/'.basename($p))], $added);
            unset($change['paths']);
            $changes[] = $change;
        }

        return $changes;
    }
}
