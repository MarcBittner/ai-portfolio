<?php
declare(strict_types=1);

namespace Club\Tests;

use Club\App;
use PHPUnit\Framework\TestCase;
use Symfony\Component\HttpFoundation\Request;

final class AppTest extends TestCase
{
    public function testHealthAndHome(): void
    {
        $app = new App();
        self::assertSame(200, $app->handle(Request::create('/health'))->getStatusCode());
        $home = $app->handle(Request::create('/'));
        self::assertStringContainsString('Club platform change review', (string) $home->getContent());
    }

    public function testEstimateAndAdr(): void
    {
        $app = new App();
        $est = json_decode((string) $app->handle(Request::create('/api/estimate?scenario=tee-time-release&cache=1'))->getContent(), true);
        self::assertGreaterThan(0, $est['delta_monthly']);
        $adr = json_decode((string) $app->handle(Request::create('/api/adr?scenario=second-region'))->getContent(), true);
        self::assertStringStartsWith('# ADR:', $adr['markdown']);
    }

    public function testReviewValidatesBodyAndMethod(): void
    {
        $app = new App();
        $bad = $app->handle(Request::create('/api/query-review', 'POST', content: '{}'));
        self::assertSame(400, $bad->getStatusCode());
        $get = $app->handle(Request::create('/api/query-review'));
        self::assertSame(405, $get->getStatusCode());
        self::assertSame(404, $app->handle(Request::create('/missing'))->getStatusCode());
    }
}
