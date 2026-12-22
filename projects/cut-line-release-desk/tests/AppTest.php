<?php

declare(strict_types=1);

namespace Desk\Tests;

use Desk\App;
use Desk\Db;
use Desk\Seed;
use PHPUnit\Framework\TestCase;
use Symfony\Component\HttpFoundation\Request;

final class AppTest extends TestCase
{
    private App $app;

    protected function setUp(): void
    {
        $url = getenv('DATABASE_URL');
        if (!$url) {
            self::markTestSkipped('DATABASE_URL is not set');
        }
        $db = Db::connect($url);
        Seed::run($db);
        $this->app = new App($db);
    }

    /** @return array{0:int,1:array<string,mixed>} */
    private function call(string $method, string $path, array $body = []): array
    {
        $response = $this->app->handle(Request::create($path, $method, content: json_encode($body)));

        return [$response->getStatusCode(), json_decode((string) $response->getContent(), true)];
    }

    public function testAnAcceptedPlanIsMarkedStaleOnceTheWorkChanges(): void
    {
        [, $state] = $this->call('POST', '/api/accept', ['signed_by' => 'Product lead']);
        self::assertTrue($state['plan']['accepted']['current']);
        self::assertSame(62, $state['plan']['used']);

        [, $state] = $this->call('POST', '/api/cycle', ['toil' => 30, 'incidents' => 6]);
        self::assertFalse($state['plan']['accepted']['current']);
        self::assertSame(36, $state['plan']['used']);
    }

    public function testTheServerRefusesGoUntilTheEvidenceIsThere(): void
    {
        $evidence = ['decision' => 'go', 'rollback' => 'Revert and purge', 'oncall' => 'Sam'];
        $this->call('POST', '/api/release/check', $evidence);
        [$status, $state] = $this->call('POST', '/api/release/decide', $evidence);
        self::assertSame(422, $status);
        self::assertSame([], $state['release']['log']);

        $this->call('POST', '/api/release/fix');
        $this->call('POST', '/api/release/check', $evidence);
        [$status, $state] = $this->call('POST', '/api/release/decide', $evidence);
        self::assertSame(200, $status);
        self::assertSame('go', $state['release']['log'][0]['decision']);
    }
}
