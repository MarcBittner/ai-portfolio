<?php

declare(strict_types=1);

namespace Desk\Tests;

use Desk\Delivery;
use Desk\Plan;
use Desk\Release;
use PHPUnit\Framework\TestCase;

final class RulesTest extends TestCase
{
    public function testNothingBelowTheCutLineIsCommittedEvenIfItWouldFit(): void
    {
        $item = fn (int $days) => ['title' => "t{$days}", 'days' => $days, 'needs_team' => '', 'agreed' => false, 'unknown' => ''];
        $cycle = ['engineers' => 1, 'workdays' => 20, 'oncall' => 5, 'toil' => 5, 'incidents' => 0, 'leave' => 0];
        $plan = Plan::build([$item(8), $item(9), $item(1)], $cycle);

        self::assertSame([true, false, false], array_column($plan['items'], 'committed'));
        self::assertSame(8, $plan['used']);
    }

    public function testTheProposedAllowlistFailsAndTheFixPasses(): void
    {
        self::assertSame([true, false, true, false], array_column(Release::checks('proposed'), 'pass'));
        self::assertSame([true, true, true, true], array_column(Release::checks('fixed'), 'pass'));
    }

    public function testGoStaysBlockedUntilTheCurrentVersionWasChecked(): void
    {
        $state = ['version' => 'fixed', 'checked_version' => 'proposed', 'rollback' => 'revert', 'oncall' => 'Sam'];

        self::assertSame(['The checks have not been run on this version.'], Release::view($state)['blockers']);
    }

    public function testDeliveryNumbersComeFromTheRecords(): void
    {
        $row = fn (int $wait, bool $failed) => ['ai_assisted' => true, 'build_h' => 4, 'wait_review_h' => $wait, 'review_h' => 2, 'wait_release_h' => 6, 'failed' => $failed, 'restore_min' => $failed ? 30 : null];
        $summary = Delivery::summary([$row(36, false), $row(36, true)]);

        self::assertSame(['0.2', '2', '50%', '30'], array_column($summary['numbers'], 'value'));
        self::assertSame([false, true, false, false], array_column($summary['stages'], 'bottleneck'));
    }
}
