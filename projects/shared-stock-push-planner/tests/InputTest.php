<?php

declare(strict_types=1);

namespace StockPush\Tests;

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use StockPush\BadInput;
use StockPush\Input;
use StockPush\Planner;

final class InputTest extends TestCase
{
    private const GOOD = [
        'stock' => "part,on_hand\nkettle,10\n",
        'products' => "product,part,quantity\n\"Kettle, red\",kettle,1\n",
        'channels' => "channel,updates_per_minute,delay_minutes\nWeb,10,0\n",
        'listings' => "channel,product,shown,sales_per_hour\nWeb,\"Kettle, red\",10,2.5\n",
    ];

    public function testReadsWhatASpreadsheetWrites(): void
    {
        $in = Input::read("\u{FEFF}Part;On_Hand\r\nkettle;10\r\n\r\n", self::GOOD['products'], self::GOOD['channels'], self::GOOD['listings']);
        self::assertSame(['kettle' => 10], $in->stock);
        self::assertSame(['Kettle, red' => ['kettle' => 1]], $in->products);
        self::assertSame(2.5, $in->listings[0]['rate']);
    }

    /** @return array<string,array{string,string,string}> */
    public static function faults(): array
    {
        return [
            'empty' => ['stock', '', 'Stock: is empty'],
            'only a header' => ['listings', "channel,product,shown,sales_per_hour\n", 'Listings: has no rows'],
            'wrong columns' => ['stock', "sku,qty\nkettle,1\n", 'Stock: needs the columns part, on_hand'],
            'negative' => ['stock', "part,on_hand\nkettle,-1\n", 'Stock, row 2: on_hand'],
            'a word for a number' => ['stock', "part,on_hand\nkettle,many\n", 'Stock, row 2: on_hand'],
            'an endless number' => ['stock', "part,on_hand\nkettle,99999999999999999999\n", 'Stock, row 2: on_hand'],
            'twice' => ['stock', "part,on_hand\nkettle,1\nkettle,2\n", 'Stock, row 3: kettle is already there'],
            'unknown part' => ['products', "product,part,quantity\nKettle,pot,1\n", 'Products, row 2: no part pot'],
            'no units' => ['products', "product,part,quantity\nKettle,kettle,0\n", 'Products, row 2: quantity'],
            'unknown channel' => ['listings', "channel,product,shown,sales_per_hour\nShop,\"Kettle, red\",1,1\n", 'Listings, row 2: no channel Shop'],
            'unknown product' => ['listings', "channel,product,shown,sales_per_hour\nWeb,Pot,1,1\n", 'Listings, row 2: no product Pot'],
            'missing cell' => ['listings', "channel,product,shown,sales_per_hour\nWeb,\"Kettle, red\",1\n", 'Listings, row 2: has 3 cells'],
            'no updates' => ['channels', "channel,updates_per_minute,delay_minutes\nWeb,0,0\n", 'Channels, row 2: updates_per_minute'],
            'not text' => ['stock', "part,on_hand\n\xff\xfe,1\n", 'Stock: is not UTF-8'],
        ];
    }

    #[DataProvider('faults')]
    public function testAFaultNamesItsTableAndRow(string $table, string $csv, string $words): void
    {
        $this->expectException(BadInput::class);
        $this->expectExceptionMessage($words);
        Input::read(...array_values([...self::GOOD, $table => $csv]));
    }

    public function testNumericNamesStayNames(): void
    {
        $in = Input::read(
            "part,on_hand\n1001,10\n",
            "product,part,quantity\n2002,1001,1\n",
            "channel,updates_per_minute,delay_minutes\n3,10,0\n",
            "channel,product,shown,sales_per_hour\n3,2002,10,60\n",
        );
        self::assertSame(10, (new Planner($in, 5))->plan($in->stock, [10], [])['rows'][0]['send']);
        self::assertSame('2002', $in->listings[0]['product']);
    }

    public function testTooManyRowsAreRefused(): void
    {
        $rows = implode('', array_map(static fn (int $i): string => "p$i,1\n", range(1, Input::MOST + 1)));
        $this->expectExceptionMessage('at most');
        Input::read("part,on_hand\n" . $rows, self::GOOD['products'], self::GOOD['channels'], self::GOOD['listings']);
    }
}
