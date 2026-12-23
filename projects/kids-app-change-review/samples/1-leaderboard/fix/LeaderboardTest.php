<?php

namespace Kids\Tests\Classroom;

final class LeaderboardTest extends ApiTestCase
{
    public function testClassmatesSeeNoPrivateFields(): void
    {
        $row = $this->getJson('/classrooms/7/leaderboard')[0];

        self::assertSame(['display_name', 'puzzles_solved'], array_keys($row));
    }
}
