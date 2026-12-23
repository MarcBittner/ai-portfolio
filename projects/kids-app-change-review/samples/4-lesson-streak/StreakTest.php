<?php

namespace Kids\Tests\Lessons;

final class StreakTest extends TestCase
{
    public function testCountsDaysInARow(): void
    {
        self::assertSame(3, Streak::from(['Mon', 'Tue', 'Wed'])->days());
    }
}
