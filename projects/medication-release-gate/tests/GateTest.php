<?php

namespace Gate\Tests;

use Gate\App;
use Gate\Drill;
use Gate\Environments;
use Gate\Explain;
use Gate\Gate;
use PHPUnit\Framework\TestCase;

final class GateTest extends TestCase
{
    private string $root;
    private string $state;

    protected function setUp(): void
    {
        putenv('LLM_GATEWAY_URL');
        $this->root = dirname(__DIR__);
        $this->state = tempnam(sys_get_temp_dir(), 'state');
        unlink($this->state);
    }

    protected function tearDown(): void
    {
        @unlink($this->state);
        @unlink("$this->state.lock");
    }

    public function testShippedFilesHaveTwoEnvironmentFindings(): void
    {
        $paths = array_column((new Environments("$this->root/infra"))->findings(), 'path');
        $this->assertSame(['test.php_version', 'prod.backup_retention_days'], $paths);
    }

    public function testFaultyReleaseDelaysOvernightUrgentOrdersAndFailsSecurity(): void
    {
        $gate = new Gate($this->root);
        $result = $gate->check('4.2.0', []);
        $this->assertFalse($result['passed']);
        $this->assertCount(4, $result['security']);
        foreach ($result['canary']['examples'] as $order) {
            $this->assertTrue($order['urgent']);
            $this->assertLessThan(7, $order['hour']);
            $this->assertGreaterThan($order['was']['hours'], $order['now']['hours']);
        }
    }

    public function testFixedReleaseRoutesEveryOrderAsToday(): void
    {
        $result = (new Gate($this->root))->check('4.2.1', []);
        $this->assertTrue($result['passed']);
        $this->assertSame(0, $result['canary']['changed']);
    }

    public function testDeployIsRefusedUntilEnvironmentsAreFixedThenRollsBack(): void
    {
        $app = new App($this->root, $this->state);
        $this->assertSame(409, $app->handle('POST', '/api/deploy', ['version' => '4.2.1'])[0]);
        foreach (['test.php_version', 'prod.backup_retention_days'] as $path) {
            $this->assertSame(200, $app->handle('POST', '/api/fix', ['path' => $path])[0]);
        }
        $this->assertSame(200, $app->handle('POST', '/api/deploy', ['version' => '4.2.1'])[0]);
        $this->assertSame('4.2.1', $app->handle('GET', '/api/state', [])[1]['live']);
        $this->assertSame('4.1.0', $app->handle('POST', '/api/rollback', [])[1]['live']);
        $this->assertSame(422, $app->handle('POST', '/api/deploy', ['version' => '../current'])[0]);
    }

    public function testRestoreWithJournalLosesNothingAndWithoutItLosesOrders(): void
    {
        $with = Drill::run(true);
        $this->assertSame(0, $with['lost']);
        $this->assertTrue($with['identical']);
        $without = Drill::run(false);
        $this->assertSame(40, $without['lost']);
        $this->assertFalse($without['passed']);
    }

    public function testModelNoteIsRejectedWhenItSkipsABlockerOrClearsTheRelease(): void
    {
        $blockers = [['id' => 'SEC-1', 'text' => 'a package is vulnerable'], ['id' => 'CAN-1', 'text' => 'urgent orders wait longer']];
        $this->assertStringContainsString('CAN-1', Explain::note('4.2.0', $blockers, fn () => 'SEC-1: upgrade the vulnerable package now.')['checked']);
        $cleared = Explain::note('4.2.0', $blockers, fn () => "SEC-1: minor, it is safe to deploy.\nCAN-1: minor, it is safe to deploy.");
        $this->assertSame('Fixed template (no model)', $cleared['source']);
        $this->assertStringContainsString('no action', Explain::note('4.2.0', $blockers, fn () => "SEC-1\nCAN-1")['checked']);
        $this->assertStringContainsString('repeats', Explain::note('4.2.0', [['id' => 'SEC-1', 'text' => 'the container runs as root']], fn () => 'SEC-1: the container runs as root')['checked']);
        $good = Explain::note('4.2.0', $blockers, fn () => "CAN-1: restore the overnight routing rule.\nSEC-1: upgrade the vulnerable package.");
        $this->assertSame('Language model', $good['source']);
    }
}
