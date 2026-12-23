<?php

declare(strict_types=1);

namespace Safety\Tests;

use PHPUnit\Framework\TestCase;
use Safety\Domain\Classifier;
use Safety\Domain\Permissions;
use Safety\Domain\Threshold;
use Safety\Infrastructure\Kernel;
use Safety\Infrastructure\Notice;
use Symfony\Component\HttpFoundation\Request;

final class DeskTest extends TestCase
{
    private static Kernel $kernel;
    private static string $db;

    public static function setUpBeforeClass(): void
    {
        self::$db = tempnam(sys_get_temp_dir(), 'desk');
        putenv('DESK_DB='.self::$db);
        putenv('LLM_GATEWAY_URL=');
        self::$kernel = new Kernel('test', true);
    }

    public static function tearDownAfterClass(): void
    {
        unlink(self::$db);
    }

    protected function setUp(): void
    {
        $this->call('POST', '/api/reset');
    }

    public function testChildSafetyComesFirstAndIsHeldAutomatically(): void
    {
        $first = $this->call('GET', '/api/overview')[1]['cases'][0];
        self::assertSame(101, $first['id']);
        self::assertSame('Turn off messaging', $first['automaticHold']);
    }

    public function testRoleAndNoteAreEnforced(): void
    {
        self::assertSame(403, $this->decide(101, 'close_account', 'specialist', 'x')[0]);
        self::assertSame(403, $this->decide(101, 'dismiss', 'support', 'x')[0]);
        self::assertSame(403, $this->decide(101, 'warn', 'support', 'x')[0]);
        self::assertSame(422, $this->decide(101, 'close_account', 'lead', '')[0]);
        self::assertSame(200, $this->decide(101, 'close_account', 'lead', 'asks a child to hide the chat')[0]);
        self::assertSame(409, $this->decide(101, 'warn', 'lead', 'again')[0]);
    }

    public function testReversalRestoresTheSamePermissionsAndStaysInTheAuditLog(): void
    {
        $before = $this->call('GET', '/api/members/4')[1]['permissions'];
        $case = $this->decide(102, 'mute_24h', 'support', 'insults')[1];
        self::assertNotSame($before, $case['member']['permissions']);
        self::assertSame(403, $this->call('POST', '/api/enforcements/'.$case['enforcements'][0]['id'].'/reverse', ['role' => 'support', 'note' => 'x'])[0]);
        self::assertSame(200, $this->call('POST', '/api/enforcements/'.$case['enforcements'][0]['id'].'/reverse', ['role' => 'specialist', 'note' => 'wrong player'])[0]);
        self::assertSame($before, $this->call('GET', '/api/members/4')[1]['permissions']);
        $audit = $this->call('GET', '/api/audit')[1];
        self::assertTrue($audit['intact']);
        self::assertSame('action reversed', $audit['events'][0]['event']);
    }

    public function testEditingTheLogBreaksTheChain(): void
    {
        (new \PDO('sqlite:'.self::$db))->exec("UPDATE events SET detail = 'nothing happened' WHERE id = 2");
        self::assertFalse($this->call('GET', '/api/audit')[1]['intact']);
    }

    public function testAgeCheckChangesWhatEveryClientIsTold(): void
    {
        $allowed = fn (array $m): array => array_column(array_filter($m['permissions'], fn ($p) => $p['allowed']), 'feature');
        self::assertNotContains('message_strangers', $allowed($this->call('GET', '/api/members/8')[1]));
        self::assertContains('message_strangers', $allowed($this->call('POST', '/api/members/8/age-check', ['result' => 'adult'])[1]));
        self::assertSame([], $allowed($this->call('POST', '/api/members/8/age-check', ['result' => 'child'])[1]));
    }

    public function testDeletionHoldsEvidenceWhileACaseIsOpen(): void
    {
        $plan = $this->call('POST', '/api/members/4/deletion')[1]['deletion']['plan'];
        self::assertSame('hold', array_column($plan, 'step', 'store')['Chat messages']);
        self::assertSame(409, $this->call('POST', '/api/members/4/deletion')[0]);
        $this->decide(102, 'warn', 'support', 'first offence');
        $plan = $this->call('GET', '/api/members/4')[1]['deletion']['plan'];
        self::assertSame('delete', array_column($plan, 'step', 'store')['Chat messages']);
    }

    public function testThresholdTradesWrongRestrictionsAgainstMissedHarm(): void
    {
        $t = new Threshold(new Classifier());
        $low = $t->replay('harassment', 0.3);
        $high = $t->replay('harassment', 0.8);
        self::assertGreaterThan($high['wronglyRestricted'], $low['wronglyRestricted']);
        self::assertGreaterThan($low['harmMissed'], $high['harmMissed']);
    }

    public function testNoticeRefusesDraftsThatNameAReporter(): void
    {
        $n = new Notice('');
        self::assertTrue($n->acceptable('Your chat is muted for 24 hours. You can appeal.', 'your chat is muted for 24 hours', ['sunny_knight']));
        self::assertFalse($n->acceptable('sunny_knight complained, your chat is muted for 24 hours. Appeal.', 'your chat is muted for 24 hours', ['sunny_knight']));
        self::assertSame(409, $this->call('POST', '/api/cases/102/notice')[0]);
        $this->decide(102, 'warn', 'support', 'first offence');
        self::assertStringContainsString('warning', $this->call('POST', '/api/cases/102/notice')[1]['text']);
    }

    public function testTrustTiers(): void
    {
        self::assertSame('new', Permissions::tier(3, 500, false));
        self::assertSame('trusted', Permissions::tier(400, 900, false));
        self::assertSame('established', Permissions::tier(400, 900, true));
    }

    private function decide(int $id, string $action, string $role, string $note): array
    {
        return $this->call('POST', "/api/cases/$id/decision", ['action' => $action, 'role' => $role, 'note' => $note]);
    }

    private function call(string $method, string $uri, ?array $body = null): array
    {
        $response = self::$kernel->handle(Request::create($uri, $method, content: null === $body ? null : (string) json_encode($body)));

        return [$response->getStatusCode(), json_decode((string) $response->getContent(), true)];
    }
}
