<?php
declare(strict_types=1);

namespace Mpi\Tests;

use Mpi\App;
use Mpi\Db;
use PHPUnit\Framework\TestCase;
use Symfony\Component\HttpFoundation\Request;

final class AppTest extends TestCase
{
    public function testHealthHomeAndRoutes(): void
    {
        $app = new App(new Db('sqlite::memory:'));
        self::assertSame(200, $app->handle(Request::create('/health'))->getStatusCode());
        self::assertStringContainsString('Inspection approval call desk', (string) $app->handle(Request::create('/'))->getContent());
        self::assertSame(404, $app->handle(Request::create('/missing'))->getStatusCode());
        self::assertSame(405, $app->handle(Request::create('/api/calls'))->getStatusCode());
    }

    public function testCallThenMetrics(): void
    {
        $app = new App(new Db('sqlite::memory:'));
        $body = json_encode(['ro_id' => 'ro-4822', 'replies' => ['Go ahead and replace it.'], 'utc_hour' => 18]);
        $call = json_decode((string) $app->handle(Request::create('/api/calls', 'POST', content: $body))->getContent(), true);
        self::assertSame('approved', $call['outcome']);
        $m = json_decode((string) $app->handle(Request::create('/api/metrics'))->getContent(), true);
        self::assertSame(1, $m['calls']);
    }

    public function testBadBodyAndUnknownRoAre400(): void
    {
        $app = new App(new Db('sqlite::memory:'));
        self::assertSame(400, $app->handle(Request::create('/api/calls', 'POST', content: '{}'))->getStatusCode());
        $bad = json_encode(['ro_id' => 'nope', 'replies' => []]);
        self::assertSame(400, $app->handle(Request::create('/api/calls', 'POST', content: $bad))->getStatusCode());
    }
}
