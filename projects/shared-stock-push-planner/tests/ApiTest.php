<?php

declare(strict_types=1);

namespace StockPush\Tests;

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use StockPush\Api;

final class ApiTest extends TestCase
{
    /** @param array<string,mixed> $body */
    private static function post(string $path, array $body): array
    {
        return Api::answer('POST', $path, json_encode($body, JSON_THROW_ON_ERROR));
    }

    public function testTheSampleHourAtTwentyPastTwo(): void
    {
        [$status, $a] = self::post('/api/hour', ['seed' => 2, 'minute' => 20]);
        self::assertSame(200, $status);
        self::assertSame(0, $a['rules']['planner']['cancelled']);
        self::assertSame(7, $a['rules']['full']['cancelled']);
        self::assertCount(6, $a['rules']['full']['events']);
        self::assertLessThanOrEqual($a['channels'][1]['perMinute'], $a['channels'][1]['go']);
    }

    public function testAnOutageIsShownWhileItLasts(): void
    {
        $body = ['seed' => 2, 'settings' => ['outage' => 'Marketplace']];
        self::assertSame(10, self::post('/api/hour', [...$body, 'minute' => 20])[1]['channels'][1]['away']);
        self::assertSame(0, self::post('/api/hour', [...$body, 'minute' => 20])[1]['channels'][1]['go']);
        self::assertSame(0, self::post('/api/hour', [...$body, 'minute' => 25])[1]['channels'][1]['away']);
    }

    /** @return array<string,array{string,string,string}> */
    public static function faults(): array
    {
        return [
            'not JSON' => ['/api/hour', '{', 'not JSON'],
            'a number' => ['/api/hour', '5', 'not JSON'],
            'late minute' => ['/api/hour', '{"minute":61}', 'minute'],
            'text for a number' => ['/api/hour', '{"settings":{"penalty":"5"}}', 'penalty'],
            'no such channel' => ['/api/many', '{"settings":{"outage":"Moon"}}', 'outage'],
            'a list for a table' => ['/api/hour', '{"tables":{"stock":[1]}}', 'stock: needs text'],
            'a table with a fault' => ['/api/many', '{"tables":{"stock":"x"}}', 'Stock: needs the columns'],
            'more buyers than fit' => ['/api/hour', '{"tables":{"listings":"channel,product,shown,sales_per_hour\\nWebshop,Mug,1,99999\\n"}}', 'more than 20,000 buyers'],
            'more buyers by the setting' => ['/api/many', '{"settings":{"pace":4},"tables":{"listings":"channel,product,shown,sales_per_hour\\nWebshop,Mug,1,5001\\n"}}', 'more than 20,000 buyers'],
            'too much' => ['/api/many', str_repeat('x', 300_001), 'too much'],
        ];
    }

    #[DataProvider('faults')]
    public function testAFaultIsASentenceWith422(string $path, string $body, string $words): void
    {
        [$status, $answer] = Api::answer('POST', $path, $body);
        self::assertSame(422, $status);
        self::assertStringContainsString($words, $answer['detail']);
    }

    public function testAnUnknownAddressIs404(): void
    {
        self::assertSame(404, Api::answer('GET', '/api/hour', '')[0]);
        self::assertSame(200, Api::answer('GET', '/health', '')[0]);
    }
}
