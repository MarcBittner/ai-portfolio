<?php

declare(strict_types=1);

namespace Abuse\Tests;

use Abuse\Infrastructure\Kernel;
use PHPUnit\Framework\TestCase;
use Symfony\Component\HttpFoundation\Request;

final class DeskTest extends TestCase
{
    private static Kernel $kernel;
    private static string $db;

    public static function setUpBeforeClass(): void
    {
        self::$db = sys_get_temp_dir().'/desk-test-'.getmypid().'.sqlite';
        putenv('DESK_DB='.self::$db);
        self::$kernel = new Kernel('test', true);
    }

    public static function tearDownAfterClass(): void
    {
        @unlink(self::$db);
    }

    protected function setUp(): void
    {
        $this->call('POST', '/api/reset');
    }

    public function testActingAloneMissesAttackersAndLinkingFindsThem(): void
    {
        [$own, $linked, $network] = $this->campaign('logins')['options'];
        self::assertSame([4, 6, 0], [$own['stopped'], $own['attackers'], $own['genuineHit']]);
        self::assertSame([6, 0], [$linked['stopped'], $linked['genuineHit']]);
        self::assertSame(3, $network['genuineHit']);
    }

    public function testLinkingCanCatchAFamilyMember(): void
    {
        $linked = $this->campaign('prizes')['options'][1];
        self::assertContains('little_sister', $linked['restricted']);
        self::assertSame(1, $linked['genuineHit']);
    }

    public function testResponseNeedsAReasonAndMovesTheRisk(): void
    {
        self::assertSame(422, $this->call('POST', '/api/campaigns/logins/response', ['option' => 'linked', 'reason' => ' '])[0]);
        self::assertSame('High', $this->campaign('logins')['risk']['level']);
        $this->call('POST', '/api/campaigns/logins/response', ['option' => 'linked', 'reason' => 'Shared devices']);
        self::assertSame('Medium', $this->campaign('logins')['risk']['level']);
    }

    public function testAFixClosesOnlyWhenTheReplayPasses(): void
    {
        foreach (['logins' => [10, 4], 'trials' => [1, 2], 'prizes' => [1, 2]] as $id => [$bad, $good]) {
            self::assertSame(409, $this->call('POST', "/api/campaigns/$id/fix", ['limit' => $bad])[0], $id);
            self::assertSame(200, $this->call('POST', "/api/campaigns/$id/fix", ['limit' => $good])[0], $id);
            self::assertSame($good, $this->campaign($id)['closedLimit']);
        }
    }

    public function testContainedAndClosedIsLow(): void
    {
        $this->call('POST', '/api/campaigns/logins/response', ['option' => 'linked', 'reason' => 'Shared devices']);
        $this->call('POST', '/api/campaigns/logins/fix', ['limit' => 4]);
        self::assertSame('Low', $this->campaign('logins')['risk']['level']);
    }

    public function testBadInputIsRefused(): void
    {
        self::assertSame(404, $this->call('POST', '/api/campaigns/nothing/response', ['option' => 'own', 'reason' => 'x'])[0]);
        self::assertSame(422, $this->call('GET', '/api/campaigns/logins/replay?limit=999')[0]);
    }

    /** @return array<string, mixed> */
    private function campaign(string $id): array
    {
        return array_column($this->call('GET', '/api/state')[1]['campaigns'], null, 'id')[$id];
    }

    /**
     * @param array<string, mixed>|null $body
     *
     * @return array{int, array<string, mixed>}
     */
    private function call(string $method, string $path, ?array $body = null): array
    {
        $response = self::$kernel->handle(Request::create($path, $method, content: null === $body ? null : (string) json_encode($body)));

        return [$response->getStatusCode(), (array) json_decode((string) $response->getContent(), true)];
    }
}
