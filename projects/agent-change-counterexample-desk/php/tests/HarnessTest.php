<?php

declare(strict_types=1);

namespace Desk\Tests;

use Desk\LoggedPdo;
use Desk\SqlLog;
use Desk\Walk;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class HarnessTest extends TestCase
{
    private const CHANGE = __DIR__ . '/../samples/attempt-3/OrderHistory.php';

    public static function setUpBeforeClass(): void
    {
        require_once self::CHANGE;
    }

    public function testCountsEveryWayAChangeCanRunSql(): void
    {
        $log = new SqlLog(__FILE__);
        $db = new LoggedPdo($log);
        $db->exec('CREATE TABLE t (n INTEGER)');
        $db->query('SELECT 1');
        $twice = $db->prepare('INSERT INTO t VALUES (:n)');
        $twice->execute(['n' => 1]);
        $twice->bindValue('n', 2);
        $twice->execute();
        $line = __LINE__ - 1;

        $entries = $log->take();
        self::assertCount(4, $entries);
        self::assertSame([[], [], ['n' => 1], ['n' => 2]], array_column($entries, 'params'));
        self::assertSame($line, $entries[3]['line']);
        self::assertSame([], $log->take());
    }

    public function testWalksToTheEndAndOpensEveryOrderByNumber(): void
    {
        $order = static fn (int $id, int $company, string $at) => [
            'id' => $id, 'company' => $company, 'placedAt' => $at, 'discountBp' => 0, 'invoice' => null,
            'lines' => [['quantity' => 2, 'unitCents' => 150]],
        ];
        $trace = Walk::run([
            'viewer' => 1, 'pageSize' => 1, 'late' => $order(9, 1, '2026-11-09 09:00:00'),
            'orders' => [$order(1, 1, '2026-11-02 09:00:00'), $order(2, 2, '2026-11-02 09:00:00'), $order(3, 1, '2026-11-02 09:00:00')],
        ], (string) realpath(self::CHANGE));

        $shown = array_map(static fn (array $p) => array_column($p['response']['data']['orders']['nodes'], 'id'), $trace['pages']);
        self::assertSame([[3], [1]], $shown);
        self::assertSame(300, $trace['pages'][0]['response']['data']['orders']['nodes'][0]['totalCents']);
        self::assertSame([1, null, 3], array_map(static fn (array $x) => $x['response']['data']['order']['id'] ?? null, $trace['byId']));
        self::assertFalse($trace['endless']);
        self::assertNotNull($trace['pages'][1]['sql'][0]['line']);
    }

    /** @return array<string, array{int}> */
    public static function attempts(): array
    {
        return ['attempt 1' => [1], 'attempt 2' => [2], 'attempt 3' => [3]];
    }

    #[DataProvider('attempts')]
    public function testEveryAttemptPassesItsOwnTests(int $attempt): void
    {
        $dir = sys_get_temp_dir() . '/desk-' . bin2hex(random_bytes(6));
        mkdir($dir);
        foreach (['OrderHistory.php', 'OrderHistoryTest.php'] as $file) {
            copy(__DIR__ . "/../samples/attempt-$attempt/$file", "$dir/$file");
        }
        file_put_contents("$dir/job.json", '{"mode":"tests"}');
        exec(escapeshellarg(PHP_BINARY) . ' ' . escapeshellarg(__DIR__ . '/../src/run.php') . ' ' . escapeshellarg($dir));
        $result = json_decode((string) file_get_contents("$dir/result.json"), true);
        array_map(unlink(...), glob("$dir/*") ?: []);
        rmdir($dir);

        self::assertCount(4 + $attempt, $result['tests']);
        self::assertSame([true], array_values(array_unique(array_column($result['tests'], 'pass'))));
    }
}
