<?php

namespace Kids\Tests\Classroom;

final class CoachNoteTest extends ApiTestCase
{
    public function testCoachCanSendANote(): void
    {
        $this->postJson('/classrooms/7/notes', ['student' => 3, 'message' => 'Well done'])->assertStatus(204);
    }
}
