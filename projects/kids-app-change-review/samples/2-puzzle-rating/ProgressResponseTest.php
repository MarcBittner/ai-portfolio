<?php

namespace Kids\Tests\Puzzles;

final class ProgressResponseTest extends TestCase
{
    public function testSendsPuzzleRating(): void
    {
        self::assertArrayHasKey('puzzle_rating', (new ProgressResponse())->toArray(new Progress(900, 14)));
    }
}
