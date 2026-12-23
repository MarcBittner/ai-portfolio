<?php

declare(strict_types=1);

namespace Review\Application;

use Review\Domain\Change;
use Review\Domain\Finding;
use Review\Domain\Rule\ChildDataExposure;
use Review\Domain\Rule\ClientContract;
use Review\Domain\Rule\MissingAccessCheck;
use Review\Domain\Rule\ReviewStandard;
use Review\Domain\Rule\Rule;
use Review\Domain\Rule\TrackerInKidsApp;
use Review\Domain\Rule\UnsafeSql;
use Review\Domain\Rule\UnscreenedMessage;
use Review\Domain\Severity;

final class ReviewChange
{
    /** @var list<Rule> */
    private array $rules;

    public function __construct()
    {
        $this->rules = [
            new ChildDataExposure(), new UnscreenedMessage(), new TrackerInKidsApp(), new MissingAccessCheck(),
            new UnsafeSql(), new ClientContract(), new ReviewStandard(),
        ];
    }

    /** @return array{verdict: 'blocked'|'warnings'|'ready', findings: list<Finding>, checks: list<array{name: string, passed: bool}>} */
    public function __invoke(Change $change): array
    {
        $findings = $checks = [];
        foreach ($this->rules as $rule) {
            $hits = $rule->check($change);
            $checks[] = ['name' => $rule->name(), 'passed' => [] === $hits];
            array_push($findings, ...$hits);
        }
        $blocked = array_filter($findings, static fn (Finding $f) => Severity::Blocker === $f->severity);

        return ['verdict' => $blocked ? 'blocked' : ($findings ? 'warnings' : 'ready'), 'findings' => $findings, 'checks' => $checks];
    }
}
