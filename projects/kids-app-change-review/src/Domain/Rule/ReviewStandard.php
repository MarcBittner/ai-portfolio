<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

use Review\Domain\Change;
use Review\Domain\Finding;
use Review\Domain\Severity;

final class ReviewStandard implements Rule
{
    public function name(): string
    {
        return 'Review standard for agent work';
    }

    public function check(Change $change): array
    {
        if (!$change->writtenByAgent()) {
            return [];
        }
        $found = [];
        if ('' === $change->specLink) {
            $found[] = $this->finding(Severity::Warning, 'No written spec is linked', 'The reviewer cannot tell what the agent was asked to do.', 'Link the spec you worked from in the change description.');
        }
        if (!$change->inLayer('test')) {
            $found[] = $this->finding(Severity::Blocker, 'No test came with the change', 'Nothing will notice when the next agent run breaks this behaviour.', 'Every change ships with a test that fails without it.');
        }
        if ('' === $change->reviewer) {
            $found[] = $this->finding(Severity::Blocker, 'No engineer has put their name to it', 'Agent-written code still needs one person accountable for it.', 'Ask a named engineer to review before release.');
        }

        return $found;
    }

    private function finding(Severity $severity, string $title, string $why, string $instruction): Finding
    {
        return new Finding($this->name(), 'Review', $severity, $title, $why, $instruction);
    }
}
