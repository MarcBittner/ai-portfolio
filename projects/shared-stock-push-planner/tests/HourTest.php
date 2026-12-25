<?php

declare(strict_types=1);

namespace StockPush\Tests;

use PHPUnit\Framework\TestCase;
use StockPush\Hour;
use StockPush\Input;
use StockPush\Sample;
use StockPush\Settings;

final class HourTest extends TestCase
{
    private static function tiny(int $stock, int $shown): Input
    {
        return Input::read(
            "part,on_hand\nkettle,$stock\n",
            "product,part,quantity\nKettle,kettle,1\n",
            "channel,updates_per_minute,delay_minutes\nWeb,1,0\nMarket,1,3\n",
            "channel,product,shown,sales_per_hour\nWeb,Kettle,$shown,60\nMarket,Kettle,$shown,60\n",
        );
    }

    public function testTwoBuyersForTheLastUnitMakeOneCancelledOrder(): void
    {
        $hour = new Hour(self::tiny(1, 1), new Settings());
        $end = $hour->play([[0, 1]], 1)['full'];
        self::assertSame([1, 1, 0], [$end['sold'], $end['cancelled'], $end['missed']]);
        self::assertSame(1, $end['events'][0]['listing']);
        self::assertSame(0, $end['stock']['kettle']);
    }

    public function testABuyerWhoSeesSoldOutWhileThereIsStockIsMissed(): void
    {
        $end = (new Hour(self::tiny(5, 0), new Settings()))->play([[1]], 1)['full'];
        self::assertSame([0, 0, 1], [$end['sold'], $end['cancelled'], $end['missed']]);
    }

    public function testABuyerWhoSeesSoldOutWhenItIsTrueIsNotCounted(): void
    {
        $end = (new Hour(self::tiny(0, 0), new Settings()))->play([[1]], 1)['full'];
        self::assertSame([0, 0, 0], [$end['sold'], $end['cancelled'], $end['missed']]);
    }

    public function testANumberArrivesAfterTheDelayOfItsChannel(): void
    {
        // Sent at the start of minute 0. Web shows it at once, Market three minutes later.
        $hour = new Hour(self::tiny(5, 9), new Settings());
        self::assertSame([5, 9], $hour->play([[], [], []], 3)['full']['shown']);
        self::assertSame([5, 5], $hour->play([[], [], [], []], 4)['full']['shown']);
    }

    public function testFirstChangedGoesFirstAndCarriesTheNewestNumber(): void
    {
        $in = Input::read(
            "part,on_hand\na,5\nb,5\n",
            "product,part,quantity\nA,a,1\nB,b,1\n",
            "channel,updates_per_minute,delay_minutes\nM,1,0\nWeb,9,0\n",
            "channel,product,shown,sales_per_hour\nM,A,5,1\nM,B,9,1\nWeb,A,5,1\n",
        );
        $hour = new Hour($in, new Settings());
        // B is out of date from the start. A changes in minute 0 and again in minute 1, so it goes second, with 4 and then 3.
        self::assertSame([5, 5], array_slice($hour->play([[2]], 1)['full']['shown'], 0, 2));
        self::assertSame([3, 5], array_slice($hour->play([[2], [2], []], 3)['full']['shown'], 0, 2));
    }

    public function testTheSameHourGivesTheSameResultAndUnitsAddUp(): void
    {
        $in = Sample::input();
        $hour = new Hour($in, new Settings());
        $a = $hour->run(7, 60);
        self::assertSame($a, (new Hour($in, new Settings()))->run(7, 60));
        foreach (Hour::RULES as $rule) {
            $end = $a['rules'][$rule];
            self::assertSame(array_sum($in->stock) - array_sum($end['stock']), $end['units'], $rule);
            self::assertGreaterThanOrEqual(0, min($end['stock']));
            self::assertGreaterThanOrEqual(0, min($end['shown']));
            self::assertCount($end['cancelled'], $end['events']);
        }
    }

    public function testStoppingEarlyShowsTheSameFirstMinutes(): void
    {
        $hour = new Hour(Sample::input(), new Settings());
        $early = $hour->run(3, 10)['rules']['planner'];
        $late = $hour->run(3, 60)['rules']['planner'];
        self::assertSame($early['events'], array_values(array_filter($late['events'], static fn (array $e): bool => $e['minute'] < 10)));
    }

    public function testAnOutageFreezesTheChannelAndEndsIt(): void
    {
        $in = self::tiny(50, 50);
        $settings = new Settings(outage: 'Market', from: 0, to: 5);
        $hour = new Hour($in, $settings);
        $buy = static fn (int $minutes): array => array_fill(0, $minutes, [0]);
        self::assertSame(50, $hour->play($buy(5), 5)['planner']['shown'][1]);
        // The first number after the outage leaves in minute 5 and shows three minutes later.
        self::assertLessThan(50, $hour->play($buy(9), 9)['planner']['shown'][1]);
    }

    public function testOverManyHoursThePlannerDoesBetterThanBothRulesOnTheSample(): void
    {
        $many = (new Hour(Sample::input(), new Settings()))->many(60);
        self::assertGreaterThan($many['full']['score'], $many['planner']['score']);
        self::assertGreaterThan($many['buffer']['score'], $many['planner']['score']);
        self::assertSame(60, $many['wins']['full']['better'] + $many['wins']['full']['same'] + $many['wins']['full']['worse']);
    }
}
