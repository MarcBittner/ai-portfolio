<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

use Review\Domain\Change;
use Review\Domain\Finding;
use Review\Domain\Severity;

final class UnscreenedMessage implements Rule
{
    public function name(): string
    {
        return 'Unfiltered text to a child';
    }

    public function check(Change $change): array
    {
        $found = [];
        foreach ($change->inLayer('backend') as $file) {
            if (!preg_match('/->get(String)?\(\s*[\'"](message|comment|text|bio)[\'"]/', $file->content, $m)) {
                continue;
            }
            $calls = (new PhpSource($file->content))->methodCalls();
            $missing = array_filter([
                isset($calls['screen']) ? null : 'no word filter',
                isset($calls['requireparentconsent']) ? null : 'no parent consent check',
            ]);
            if ($missing) {
                $found[] = new Finding(
                    $this->name(), 'Child safety', Severity::Blocker,
                    'Free text reaches a child with '.implode(' and ', $missing),
                    'An adult or another child can write anything to a child, and the parent has not agreed to messages.',
                    'Any typed text shown to a child goes through moderation->screen() and consent->requireParentConsent() first.',
                    $file->path, $file->lineOf($m[0]),
                );
            }
        }

        return $found;
    }
}
