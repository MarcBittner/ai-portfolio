<?php
declare(strict_types=1);

namespace Club\Tests;

use Club\CostEstimator;
use PHPUnit\Framework\TestCase;

final class CostEstimatorTest extends TestCase
{
    public function testPicksSmallestInstanceThatFitsQps(): void
    {
        $e = new CostEstimator();
        self::assertSame('db.r6g.large', $e->pickRds(800));
        self::assertSame('db.r6g.xlarge', $e->pickRds(801));
        self::assertSame('db.r6g.8xlarge', $e->pickRds(1_000_000));
    }

    public function testReleaseSurgeRaisesCostAndCacheShrinksTheDatabase(): void
    {
        $e = new CostEstimator();
        $plain = $e->compare('tee-time-release', false, false);
        $cached = $e->compare('tee-time-release', true, false);
        self::assertGreaterThan(0, $plain['delta_monthly']);
        self::assertSame('db.r6g.4xlarge', $plain['proposed']['rds_class']);
        self::assertLessThan($plain['proposed']['db_qps'], $cached['proposed']['db_qps']);
        self::assertLessThan($plain['proposed']['monthly_total'], $cached['proposed']['monthly_total']);
        self::assertArrayHasKey('ElastiCache for Redis (2 nodes)', $cached['proposed']['lines']);
    }

    public function testSavingsPlanOnlyDiscountsComputeAndDatabase(): void
    {
        $e = new CostEstimator();
        $a = $e->compare('member-app-notify', false, false)['proposed'];
        $b = $e->compare('member-app-notify', false, true)['proposed'];
        self::assertGreaterThan(0, $b['savings_plan_discount']);
        self::assertEqualsWithDelta($a['monthly_total'] - $b['savings_plan_discount'], $b['monthly_total'], 0.02);
    }

    public function testSecondRegionDoublesTheStack(): void
    {
        $r = (new CostEstimator())->compare('second-region', false, false)['proposed'];
        self::assertArrayHasKey('Standby region (same stack, repeated)', $r['lines']);
    }

    public function testUnknownScenarioIsRejected(): void
    {
        $this->expectException(\InvalidArgumentException::class);
        (new CostEstimator())->compare('nope', false, false);
    }
}
