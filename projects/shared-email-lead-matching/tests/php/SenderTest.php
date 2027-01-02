<?php

use LeadMatching\PdoDb;
use LeadMatching\SalesforceClient;
use LeadMatching\Sender;
use LeadMatching\Store;
use PHPUnit\Framework\TestCase;

/** The worker against the stand-in over real HTTP, with each fault switched on. */
final class SenderTest extends TestCase
{
    private static $server;
    private static string $url;
    private static string $dir;
    private Store $store;
    private int $now = 1_800_000_000;

    public static function setUpBeforeClass(): void
    {
        self::$dir = sys_get_temp_dir() . '/lm-standin-' . getmypid();
        @mkdir(self::$dir);
        $port = 8700 + getmypid() % 200;
        self::$url = "http://127.0.0.1:$port";
        self::$server = proc_open(
            [PHP_BINARY, '-S', "127.0.0.1:$port", __DIR__ . '/../../standin/index.php'],
            [1 => ['file', '/dev/null', 'w'], 2 => ['file', '/dev/null', 'w']],
            $pipes,
            null,
            ['STANDIN_DB' => self::$dir . '/standin.sqlite', 'PHP_CLI_SERVER_WORKERS' => '2'] + getenv()
        );
        for ($i = 0; $i < 100 && !@fsockopen('127.0.0.1', $port); $i++) {
            usleep(50_000);
        }
    }

    public static function tearDownAfterClass(): void
    {
        proc_terminate(self::$server);
        array_map('unlink', glob(self::$dir . '/*'));
        rmdir(self::$dir);
    }

    protected function setUp(): void
    {
        $this->control(['reset' => true]);
        $pdo = new PDO('sqlite::memory:');
        $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $this->store = new Store(new PdoDb($pdo), 'wp_lm_requests', fn () => $this->now);
        $pdo->exec(Store::sqliteSchema('wp_lm_requests'));
    }

    private function control(array $body): array
    {
        $context = stream_context_create(['http' => ['method' => 'POST', 'content' => json_encode($body), 'header' => 'Content-Type: application/json', 'timeout' => 5]]);
        return json_decode(file_get_contents(self::$url . '/control', false, $context), true);
    }

    private function sender(?callable $afterSend = null, string $rule = 'name'): Sender
    {
        return new Sender($this->store, new SalesforceClient(self::$url, SalesforceClient::curl()), $rule, $afterSend);
    }

    private function press(int $n, array $fields = []): string
    {
        $id = sprintf('00000000-0000-4000-a000-%012d', $n);
        $this->store->add($id, $fields + ['first_name' => "Person$n", 'last_name' => 'Holt', 'email' => "p$n@example.com", 'phone' => sprintf('21255501%02d', $n), 'wearer' => '']);
        return $id;
    }

    /** Runs the worker as a system scheduler would, moving the clock past every waiting time. */
    private function drain(Sender $sender, int $rounds = 30): void
    {
        for ($i = 0; $i < $rounds && $this->store->waiting() > 0; $i++) {
            $sender->run(50);
            $this->now += 3600;
        }
    }

    private function assertEachPressThereOnce(array $ids): void
    {
        $records = $this->control([]);
        $sent = array_column($records['requests'], 'Submission_Id__c');
        sort($sent);
        sort($ids);
        $this->assertSame($ids, $sent);
        $this->assertSame(0, $this->store->waiting());
    }

    public static function faults(): array
    {
        return ['answer lost after saving' => ['lose_answer'], 'busy' => ['busy'], 'over the request limit' => ['limit']];
    }

    #[\PHPUnit\Framework\Attributes\DataProvider('faults')]
    public function testAFaultNeitherLosesNorDoublesAPress(string $fault): void
    {
        $ids = array_map(fn ($n) => $this->press($n), range(1, 6));
        $this->control(['faults' => [$fault => 3]]);
        $this->drain($this->sender());
        $this->assertGreaterThan(0, $this->control([])['faulted'][$fault]);
        $this->assertEachPressThereOnce($ids);
    }

    public function testAWorkerThatDiesBetweenSendingAndNotingDoesNotDouble(): void
    {
        $ids = [$this->press(1), $this->press(2)];
        $died = false;
        $sender = $this->sender(function () use (&$died) {
            if (!$died) {
                $died = true;
                throw new RuntimeException('the worker died here');
            }
        });
        try {
            $sender->run(50);
            $this->fail('the worker should have died');
        } catch (RuntimeException) {
        }
        $this->now += 3600;
        $this->drain($this->sender());
        $this->assertEachPressThereOnce($ids);
    }

    public function testTwoWorkersCannotTakeTheSameRow(): void
    {
        $this->press(1);
        $this->sender()->decide();
        $first = $this->store->claim();
        $this->assertNotNull($first);
        $this->assertNull($this->store->claim());
    }

    public function testAFieldTooLongIsNotTriedAgainAndIsNamed(): void
    {
        $this->press(1, ['first_name' => str_repeat('A', 60)]);
        $this->drain($this->sender());
        $row = $this->store->all()[0];
        $this->assertSame(['refused', 'FirstName', '1'], [$row['status'], $row['refused_field'], (string) $row['attempts']]);
    }

    public function testAMissingLastNameIsNotTriedAgainAndIsNamed(): void
    {
        $this->press(1, ['last_name' => '']);
        $this->drain($this->sender());
        $row = $this->store->all()[0];
        $this->assertSame(['refused', 'LastName'], [$row['status'], $row['refused_field']]);
    }

    public function testSeveralMatchingRecordsGoToAColleague(): void
    {
        $id = $this->press(1);
        $this->control(['seed_twins' => $id]);
        $this->drain($this->sender());
        $this->assertSame('refused', $this->store->all()[0]['status']);
    }

    public function testTheSameIdWithOtherContentIsRefusedNotOverwritten(): void
    {
        $id = $this->press(1);
        $this->assertSame('repeat', $this->store->add($id, ['first_name' => 'Person1', 'last_name' => 'Holt', 'email' => 'p1@example.com', 'phone' => '2125550101', 'wearer' => '']));
        $this->assertSame('conflict', $this->store->add($id, ['first_name' => 'Other', 'last_name' => 'Holt', 'email' => 'p1@example.com', 'phone' => '2125550101', 'wearer' => '']));
        $this->assertCount(1, $this->store->all());
        $this->assertSame('Person1', $this->store->all()[0]['first_name']);
    }

    public function testNoRuleEverLosesARequestAndTheFirstAdStays(): void
    {
        foreach (\LeadMatching\PersonMatcher::RULES as $rule) {
            $this->setUp();
            $same = ['first_name' => 'Ada', 'email' => 'ada@example.com', 'phone' => '2125550160'];
            $ids = [
                $this->press(1, $same + ['utm_source' => 'google']),
                $this->press(2, $same + ['utm_source' => 'facebook']),
            ];
            $this->drain($this->sender(null, $rule));
            $this->assertCount(2, $this->store->all(), $rule);
            $lead = $this->control([])['leads'];
            $this->assertCount(1, $lead, $rule);
            if ($rule === 'name') {
                $this->assertSame('google', $lead[0]['First_UTM_Source__c']);
                $this->assertSame('facebook', $lead[0]['Later_UTM_Sources__c']);
            }
            $this->assertEachPressThereOnce($ids);
        }
    }
}
