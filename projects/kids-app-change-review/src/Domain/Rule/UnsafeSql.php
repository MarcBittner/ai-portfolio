<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

use Review\Domain\Change;
use Review\Domain\Finding;
use Review\Domain\Severity;

final class UnsafeSql implements Rule
{
    public function name(): string
    {
        return 'SQL built from input';
    }

    public function check(Change $change): array
    {
        $found = [];
        foreach ($change->inLayer('backend') as $file) {
            foreach ((new PhpSource($file->content))->sqlBuiltFromVariables() as $line) {
                $found[] = new Finding(
                    $this->name(), 'Security', Severity::Blocker,
                    'A typed value is pasted into the database query',
                    'A crafted search can read every student record.',
                    'Database queries use bound parameters. No variables inside the query text.',
                    $file->path, $line,
                );
            }
        }

        return $found;
    }
}
