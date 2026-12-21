<?php
declare(strict_types=1);

namespace Mpi\Tests;

use Mpi\CallEngine;
use Mpi\Db;
use Mpi\Dms;
use Mpi\Intent;
use PHPUnit\Framework\TestCase;

final class CallEngineTest extends TestCase
{
    private function engine(): CallEngine
    {
        $db = new Db('sqlite::memory:');
        return new CallEngine($db, new Dms($db));
    }

    public function testStopWinsOverApproval(): void
    {
        self::assertSame(Intent::STOP, Intent::classify('yes but STOP calling me'));
        self::assertSame(Intent::DECLINE, Intent::classify('no, skip it'));
        self::assertSame(Intent::QUESTION, Intent::classify('how much is it'));
    }

    public function testPartialApprovalTotalsOnlyApprovedItems(): void
    {
        $r = $this->engine()->run('ro-4821', ['Yes, do the brakes.', 'Skip the tires.', 'Yes to the wipers.'], 18);
        self::assertSame('partial_approval', $r['outcome']);
        self::assertSame(['brakes', 'wipers'], $r['approved']);
        self::assertSame(['tires'], $r['declined']);
        self::assertSame(527.0, $r['approved_total']);
        self::assertSame('applied', $r['dms']['status']);
    }

    public function testOptOutWritesNothingToDms(): void
    {
        $r = $this->engine()->run('ro-4821', ['STOP calling me.'], 18);
        self::assertSame('opted_out', $r['outcome']);
        self::assertSame('not_needed', $r['dms']['status']);
    }

    public function testQuietHoursSuppressCall(): void
    {
        $r = $this->engine()->run('ro-4821', ['yes'], 9);
        self::assertSame('suppressed_quiet_hours', $r['outcome']);
        self::assertSame([], $r['turns']);
    }

    public function testDmsRetriesAfter503AndIgnoresRepeat(): void
    {
        $e = $this->engine();
        $first = $e->run('ro-4822', ['Go ahead and replace it.', 'No thanks.'], 18, true);
        self::assertSame('applied', $first['dms']['status']);
        self::assertSame([503, 201], array_column($first['dms']['attempts'], 'http'));
        $again = $e->run('ro-4822', ['Go ahead and replace it.', 'No thanks.'], 18, true);
        self::assertSame('duplicate_ignored', $again['dms']['status']);
    }

    public function testSlowQuestionTurnIsFlaggedAgainstBudget(): void
    {
        $long = str_repeat('why is that so? ', 12);
        self::assertGreaterThan(CallEngine::TURN_BUDGET_MS, CallEngine::turnLatencyMs($long, Intent::QUESTION));
    }
}
