<?php

declare(strict_types=1);

namespace Desk;

/** Every statement the change runs, with the line of the change that ran it. */
final class SqlLog
{
    /** @var list<array{sql: string, params: array<string|int, mixed>, line: ?int}> */
    private array $entries = [];

    public function __construct(private readonly string $changeFile)
    {
    }

    /** @param array<string|int, mixed> $params */
    public function add(string $sql, array $params): void
    {
        $line = null;
        foreach (debug_backtrace(DEBUG_BACKTRACE_IGNORE_ARGS) as $frame) {
            if (($frame['file'] ?? '') === $this->changeFile) {
                $line = $frame['line'] ?? null;
                break;
            }
        }
        $this->entries[] = ['sql' => $sql, 'params' => $params, 'line' => $line];
    }

    /** @return list<array{sql: string, params: array<string|int, mixed>, line: ?int}> */
    public function take(): array
    {
        $taken = $this->entries;
        $this->entries = [];

        return $taken;
    }
}
