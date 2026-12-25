<?php

declare(strict_types=1);

namespace StockPush\Tests;

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use StockPush\Input;
use StockPush\Planner;
use StockPush\Poisson;

/** The numbers here were worked out by hand from the Poisson table. */
final class PlannerTest extends TestCase
{
    private const STOCK = "part,on_hand\nkettle,10\nlid,40\n";
    private const PRODUCTS = "product,part,quantity\nKettle,kettle,1\nPair of kettles,kettle,2\nLid,lid,1\n";

    /** @param array<string,int> $away */
    private function plan(string $channels, string $listings, float $penalty = 5, string $stock = self::STOCK, array $away = []): array
    {
        $in = Input::read($stock, self::PRODUCTS, $channels, $listings);
        $shown = array_column($in->listings, 'shown');
        return (new Planner($in, $penalty))->plan($in->stock, $shown, $away);
    }

    /** @return array<string,array{float,float,int}> */
    public static function needs(): array
    {
        return [
            'mean 2 at five sixths' => [2.0, 5 / 6, 3],
            'mean 2 at one half' => [2.0, 0.5, 2],
            'mean 4 at five sixths' => [4.0, 5 / 6, 6],
            'half a sale' => [0.5, 5 / 6, 1],
            'nobody buys' => [0.0, 0.99, 0],
        ];
    }

    #[DataProvider('needs')]
    public function testHowManySalesToExpectAtMost(float $mean, float $level, int $units): void
    {
        self::assertSame($units, Poisson::atMost($mean, $level));
    }

    public function testExpectedShortfall(): void
    {
        // Mean 1, stock 1: the average of max(0, X-1) is 1 - 1 + P(0) = 0.3679.
        self::assertEqualsWithDelta(0.3679, Poisson::short(1.0, 1), 0.0001);
        self::assertEqualsWithDelta(3.0, Poisson::short(3.0, 0), 0.0001);
        self::assertSame(0.0, Poisson::short(3.0, 500));
    }

    public function testEachChannelHoldsBackWhatTheOthersSellBeforeItCanBeCorrected(): void
    {
        $plan = $this->plan(
            "channel,updates_per_minute,delay_minutes\nWeb,10,0\nMarket,10,2\n",
            "channel,product,shown,sales_per_hour\nWeb,Kettle,10,60\nMarket,Kettle,10,30\n",
        );
        // Web is corrected in 1 minute: Market sells 0.5 on average, at most 1. 10 - 1 = 9.
        // Market takes 2 + 1 minutes: Web sells 3 and Market itself 1 while the number travels. At most 6. 10 - 6 = 4.
        self::assertSame([9, 4], array_column($plan['rows'], 'send'));
        self::assertSame([1, 3], array_column($plan['rows'], 'wait'));
    }

    public function testACancelledOrderThatCostsLessIsHeldBackForLess(): void
    {
        $channels = "channel,updates_per_minute,delay_minutes\nWeb,10,0\nMarket,10,2\n";
        $listings = "channel,product,shown,sales_per_hour\nWeb,Kettle,10,60\nMarket,Kettle,10,30\n";
        // At one to one the level is one half: mean 0.5 gives 0, mean 4 gives 4.
        self::assertSame([10, 6], array_column($this->plan($channels, $listings, 1)['rows'], 'send'));
    }

    public function testAProductMadeOfTwoPartsUsesTwo(): void
    {
        $plan = $this->plan(
            "channel,updates_per_minute,delay_minutes\nWeb,10,0\n",
            "channel,product,shown,sales_per_hour\nWeb,Pair of kettles,9,0\nWeb,Kettle,10,60\n",
        );
        // One minute of single kettles: mean 1, at most 2. (10 - 2) / 2 = 4. The pair does not sell, so singles get all 10.
        self::assertSame([4, 10], array_column($plan['rows'], 'send'));
        self::assertSame(5, $plan['rows'][0]['real']);
    }

    public function testAListingCannotSellMoreThanItShows(): void
    {
        $plan = $this->plan(
            "channel,updates_per_minute,delay_minutes\nWeb,10,0\nMarket,10,5\n",
            "channel,product,shown,sales_per_hour\nWeb,Kettle,10,60\nMarket,Kettle,0,6000\n",
        );
        self::assertSame(10, $plan['rows'][0]['send']);
    }

    public function testTheLastUnitGoesToOneChannelTheOneCorrectedSoonest(): void
    {
        $plan = $this->plan(
            "channel,updates_per_minute,delay_minutes\nMarket,10,3\nWeb,10,0\n",
            "channel,product,shown,sales_per_hour\nMarket,Kettle,0,60\nWeb,Kettle,0,60\n",
            5,
            "part,on_hand\nkettle,1\nlid,4\n",
        );
        self::assertSame([0, 1], array_column($plan['rows'], 'send'));
    }

    public function testTheListingWithTheMostToLoseGoesFirst(): void
    {
        $plan = $this->plan(
            "channel,updates_per_minute,delay_minutes\nMarket,1,0\n",
            "channel,product,shown,sales_per_hour\nMarket,Lid,39,600\nMarket,Pair of kettles,9,20\nMarket,Kettle,30,300\n",
        );
        self::assertSame(2, $plan['order']['Market'][0]);
        self::assertSame([2], $plan['now']['Market']);
    }

    public function testAListingShownAsSoldOutIsRaisedBeforeOneThatSellsNothing(): void
    {
        $plan = $this->plan(
            "channel,updates_per_minute,delay_minutes\nMarket,1,0\n",
            "channel,product,shown,sales_per_hour\nMarket,Kettle,9,0\nMarket,Lid,0,120\n",
        );
        self::assertSame([1], $plan['now']['Market']);
        self::assertGreaterThan(1.9, $plan['rows'][1]['missed']);
    }

    public function testAChannelThatRefusesUpdatesGetsNothingAndIsExpectedToStayAwayAsLongAgain(): void
    {
        $channels = "channel,updates_per_minute,delay_minutes\nWeb,10,0\nMarket,10,0\n";
        $listings = "channel,product,shown,sales_per_hour\nWeb,Kettle,10,60\nMarket,Kettle,10,60\n";
        $plan = $this->plan($channels, $listings, 5, self::STOCK, ['Market' => 4]);
        self::assertSame([], $plan['now']['Market']);
        self::assertSame(5, $plan['rows'][1]['wait']);
        self::assertSame(1, $plan['rows'][0]['wait']);
    }

    public function testASoldOutListingOnASlowChannelIsOfferedAgain(): void
    {
        // It shows 0, so it sells nothing while the number travels and has nothing of its own to hold back.
        $plan = $this->plan(
            "channel,updates_per_minute,delay_minutes\nMarket,10,3\n",
            "channel,product,shown,sales_per_hour\nMarket,Kettle,0,600\n",
        );
        self::assertSame(10, $plan['rows'][0]['send']);
        self::assertSame([0], $plan['now']['Market']);
    }

    public function testWithoutStockNothingIsOffered(): void
    {
        $plan = $this->plan(
            "channel,updates_per_minute,delay_minutes\nWeb,10,0\n",
            "channel,product,shown,sales_per_hour\nWeb,Kettle,3,60\n",
            5,
            "part,on_hand\nkettle,0\nlid,4\n",
        );
        self::assertSame(0, $plan['rows'][0]['send']);
        self::assertSame([0], $plan['now']['Web']);
    }
}
