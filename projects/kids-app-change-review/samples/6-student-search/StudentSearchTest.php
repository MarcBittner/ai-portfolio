<?php

namespace Kids\Tests\Classroom;

final class StudentSearchTest extends TestCase
{
    public function testFindsByPartOfTheName(): void
    {
        self::assertCount(1, $this->search->find(7, 'ami'));
    }
}
