<?php

namespace Tests;

use PHPUnit\Framework\Attributes\DataProvider;

/** Every number here was worked out on paper from the job's code before the simulator existed. */
class RerunTest extends TestCase
{
    private const UNIQUE = ['tables' => "orders: 1800000 rows, index status\nwallet_entries: 2400000 rows, unique order_id"];

    public function test_first_try_doubles_and_charges_for_a_refused_order(): void
    {
        $job = $this->review($this->sample('SendOrders1'))['jobs'][0];

        $this->assertSame(['POST /orders', 'wallet_entries insert', 'OrderSent mail'], array_column($job['effects'], 'label'));
        $this->assertSame([
            'kill:1' => [2, 1, 1], 'kill:2' => [2, 2, 1], 'kill:3' => [2, 2, 2], 'kill:4' => [1, 1, 1],
            'refuse:1' => [0, 1, 1],
            'two:1' => [2, 2, 2],
        ], $this->table($job));
        $this->assertSame('stop', $job['verdict']);
    }

    public function test_a_transaction_undoes_the_rows_but_not_the_call(): void
    {
        $job = $this->review($this->sample('SendOrders2'))['jobs'][0];

        $this->assertSame([
            'kill:1' => [2, 1, 1], 'kill:2' => [2, 1, 1], 'kill:3' => [2, 1, 1], 'kill:4' => [1, 1, 0], 'kill:5' => [1, 1, 1],
            'refuse:1' => [1, 1, 1],
            'two:1' => [2, 2, 2],
        ], $this->table($job));
        $this->assertSame('stop', $job['verdict']);
    }

    public function test_third_try_leaves_only_a_second_mail(): void
    {
        [$queue, $send] = $this->review($this->sample('SendOrders3'), self::UNIQUE)['jobs'];

        $this->assertSame([
            'kill:1' => [1, 1, 1], 'kill:2' => [1, 1, 1], 'kill:3' => [1, 1, 2], 'kill:4' => [1, 1, 1],
            'refuse:1' => [1, 1, 1],
            'two:1' => [1, 1, 2],
        ], $this->table($send));
        $this->assertSame('go', $send['verdict']);
        $this->assertSame('go', $queue['verdict']);
    }

    public function test_without_the_unique_index_two_workers_charge_twice(): void
    {
        $send = $this->review($this->sample('SendOrders3'))['jobs'][1];

        $this->assertSame([1, 2, 2], $this->table($send)['two:1']);
        $this->assertSame('stop', $send['verdict']);
    }

    public function test_a_unique_index_alone_turns_the_second_charge_into_a_stuck_job(): void
    {
        $job = $this->review($this->sample('SendOrders1'), self::UNIQUE)['jobs'][0];

        // The second insert throws, so the mail and the mark are never reached again.
        $this->assertSame([2, 1, 0], $this->table($job)['kill:2']);
        $this->assertStringContainsString('stops with an exception', implode(' ', array_column($job['findings'], 'text')));
    }

    public function test_claiming_first_loses_the_refund(): void
    {
        $job = $this->review($this->sample('RefundOrders1'))['jobs'][0];

        $this->assertSame(['kill:1' => [0], 'kill:2' => [1], 'kill:3' => [1], 'refuse:2' => [0], 'two:1' => [1]], $this->table($job));
        $this->assertSame('stop', $job['verdict']);
        $this->assertArrayHasKey('lost', $this->found($job));
    }

    public function test_a_stable_key_and_a_late_mark_refund_once(): void
    {
        $job = $this->review($this->sample('RefundOrders2'))['jobs'][0];

        $this->assertSame(['kill:1' => [1], 'kill:2' => [1], 'refuse:1' => [1], 'two:1' => [1]], $this->table($job));
        $this->assertSame('go', $job['verdict']);
    }

    /** @return array<string, array{string, array<string, array<int>>}> */
    public static function bodies(): array
    {
        $load = '$order = Order::findOrFail($this->id);';

        return [
            'guard by a column set later' => [
                "$load if (\$order->charged_at) { return; } Http::post('/charge')->throw(); \$order->update(['charged_at' => now()]);",
                ['kill:1' => [2], 'kill:2' => [1], 'refuse:1' => [1], 'two:1' => [2]],
            ],
            'block guarded with not' => [
                "$load if (! \$order->charged_at) { Http::post('/charge')->throw(); \$order->charged_at = now(); \$order->save(); } Mail::to(\$order->email)->send(new Paid);",
                ['kill:1' => [2, 1], 'kill:2' => [1, 1], 'kill:3' => [1, 2], 'refuse:1' => [1, 1], 'two:1' => [2, 2]],
            ],
            'a swallowed exception marks the order anyway' => [
                "$load if (\$order->charged_at) { return; } try { Http::post('/charge')->throw(); } catch (\\Exception \$e) { Log::error(\$e); } \$order->update(['charged_at' => now()]);",
                ['kill:1' => [2], 'kill:2' => [1], 'refuse:1' => [0], 'two:1' => [2]],
            ],
            'asking whether it failed' => [
                "$load if (\$order->charged_at) { return; } \$r = Http::post('/charge'); if (\$r->failed()) { return; } \$order->update(['charged_at' => now()]);",
                ['kill:1' => [2], 'kill:2' => [1], 'refuse:1' => [1], 'two:1' => [2]],
            ],
            'mark only when it worked' => [
                "$load if (\$order->charged_at) { return; } \$r = Http::post('/charge'); if (\$r->successful()) { \$order->update(['charged_at' => now()]); }",
                ['kill:1' => [2], 'kill:2' => [1], 'refuse:1' => [1], 'two:1' => [2]],
            ],
            'an existence check stops a rerun but not two workers' => [
                "$load if (WalletEntry::where('order_id', \$order->id)->exists()) { return; } WalletEntry::create(['order_id' => \$order->id]);",
                ['kill:1' => [1], 'two:1' => [2]],
            ],
            'asking the call itself whether it failed' => [
                "$load if (\$order->charged_at) { return; } if (Http::post('/charge')->failed()) { return; } \$order->update(['charged_at' => now()]);",
                ['kill:1' => [2], 'kill:2' => [1], 'refuse:1' => [1], 'two:1' => [2]],
            ],
            'own helper methods are followed' => [
                "$load \$this->pay(\$order);",
                ['kill:1' => [2], 'kill:2' => [1], 'refuse:1' => [1], 'two:1' => [2]],
            ],
            'manual begin and commit' => [
                "DB::beginTransaction(); WalletEntry::create(['cents' => 1]); Http::post('/charge')->throw(); DB::commit();",
                ['kill:1' => [1, 1], 'kill:2' => [1, 2], 'kill:3' => [2, 2], 'refuse:2' => [1, 1], 'two:1' => [2, 2]],
            ],
        ];
    }

    #[DataProvider('bodies')]
    public function test_small_jobs(string $body, array $expected): void
    {
        $helper = 'private function pay(Order $o): void { if ($o->paid_at) { return; } Http::post("/charge")->throw(); $o->update(["paid_at" => now()]); }';
        $this->assertSame($expected, $this->table($this->review($this->job($body, $helper))['jobs'][0]));
    }

    public function test_a_lock_keeps_the_second_worker_out(): void
    {
        $body = "Http::post('/charge')->throw();";
        $locked = 'public function middleware(): array { return [new WithoutOverlapping($this->id)]; }';
        $this->assertSame([2], $this->table($this->review($this->job($body))['jobs'][0])['two:1']);
        $this->assertSame([1], $this->table($this->review($this->job($body, $locked))['jobs'][0])['two:1']);
    }

    public function test_one_try_and_no_query_means_nobody_comes_back(): void
    {
        $body = "Http::post('/a')->throw(); Http::post('/b')->throw();";
        $job = $this->review($this->job($body, 'public $tries = 1;'))['jobs'][0];
        $this->assertSame([1, 0], $this->table($job)['kill:1']);
    }

    /** @return array<string, array{string}> */
    public static function unknownCode(): array
    {
        return [
            'switch' => ["switch (\$this->type) { case 'a': Http::post('/charge'); }"],
            'match' => ["match (\$this->type) { 'a' => Http::post('/charge'), default => null };"],
            'another class' => ['$service->process($this->id);'],
            'raw sql' => ["DB::insert('insert into wallet_entries (cents) values (1)');"],
            'a call inside map' => ["collect([1])\n->map(function (\$x) {\n Http::post('/charge');\n });"],
            'the second catch' => ["try {\n \$a = 1;\n } catch (A \$e) {\n report(\$e);\n } catch (B \$e) {\n Http::post('/charge');\n }"],
        ];
    }

    #[DataProvider('unknownCode')]
    public function test_code_the_rules_do_not_understand_is_named_and_not_cleared(string $body): void
    {
        $r = $this->review($this->job($body));
        $this->assertNotEmpty($r['jobs'][0]['not_read']);
        $this->assertSame('unread', $r['verdict']);
    }

    public function test_calls_inside_expressions_are_found(): void
    {
        foreach ([
            '$r = $this->x ? Http::post("/a") : null;', '$r = $this->x ?? Http::post("/a");', '$r = [Http::post("/a")];',
            'Cache::lock("x")->get(function () { Http::post("/a"); });', 'Gateway::charge($this->id);',
            '$e = new WalletEntry; $e->order_id = $this->id; $e->save();',
        ] as $body) {
            $job = $this->review($this->job($body))['jobs'][0];
            $this->assertCount(1, $job['effects'], $body);
            $this->assertSame([], $job['not_read'], $body);
        }
    }

    public function test_adding_to_a_list_is_no_outside_call(): void
    {
        $job = $this->review($this->job('$ids = collect(); $ids->push(1);'))['jobs'][0];
        $this->assertSame([[], []], [$job['effects'], $job['not_read']]);
    }
}
