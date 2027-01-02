<?php

use LeadMatching\PressIdentity;
use PHPUnit\Framework\TestCase;

/** "Is this the same PRESS of the button?" is answered by the id alone, never by a guess about the person. */
final class PressIdentityTest extends TestCase
{
    public function testAnUnknownIdIsANewPress(): void
    {
        $this->assertSame('new', PressIdentity::decide(null, 'abc'));
    }

    public function testTheSameIdWithTheSameContentIsARepeat(): void
    {
        $a = PressIdentity::hash(['first_name' => 'Ada', 'email' => 'a@example.com']);
        $this->assertSame('repeat', PressIdentity::decide($a, PressIdentity::hash(['email' => 'a@example.com', 'first_name' => 'Ada'])));
    }

    public function testTheSameIdWithOtherContentIsRefused(): void
    {
        $a = PressIdentity::hash(['first_name' => 'Ada']);
        $this->assertSame('conflict', PressIdentity::decide($a, PressIdentity::hash(['first_name' => 'Bea'])));
    }

    public function testOnlyARandomUuidIsAnId(): void
    {
        $this->assertTrue(PressIdentity::valid('b917b83d-00f2-42f3-ad9b-2ecfcd35853f'));
        $this->assertFalse(PressIdentity::valid('a@example.com'));
        $this->assertFalse(PressIdentity::valid(''));
    }
}
