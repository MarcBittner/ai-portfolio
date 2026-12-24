<?php

declare(strict_types=1);

namespace Desk;

use RuntimeException;
use Throwable;

/** The small test runner behind it(), order(), buyer() and same(). */
final class TestKit
{
    public static string $changeFile = '';
    /** @var list<array{name: string, pass: bool, message: ?string}> */
    public static array $results = [];
    /** @var list<array{viewer: int, pageSize: int, orders: list<array<string, mixed>>, late: array<string, mixed>|null}> */
    public static array $tried = [];

    public static function it(string $name, callable $body): void
    {
        try {
            $body();
            self::$results[] = ['name' => $name, 'pass' => true, 'message' => null];
        } catch (Throwable $e) {
            self::$results[] = ['name' => $name, 'pass' => false, 'message' => $e->getMessage()];
        }
    }

    public static function same(mixed $expected, mixed $actual): void
    {
        if ($expected !== $actual) {
            throw new RuntimeException('expected ' . json_encode($expected) . ', got ' . json_encode($actual));
        }
    }
}
