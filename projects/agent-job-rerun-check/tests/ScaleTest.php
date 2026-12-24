<?php

namespace Tests;

use App\Bench\Bench;
use App\Models\Order;
use Illuminate\Support\Facades\DB;

class ScaleTest extends TestCase
{
    public function test_time_is_counted_from_the_calls_and_queries_in_the_loop(): void
    {
        $job = $this->review($this->sample('SendOrders1'), ['items' => 600, 'httpMs' => 180, 'queryMs' => 2, 'timeout' => 60])['jobs'][0];

        // One read before the loop. In the loop: merchant read, insert, update = 3 queries and 1 call = 186 ms.
        $this->assertSame(1801, $job['load']['queries']);
        $this->assertSame(600, $job['load']['calls']);
        $this->assertSame(2 + 600 * 186, $job['load']['ms']);
        $this->assertSame(323, $job['load']['killedAt']);
        $this->assertSame('stop', $this->found($job)['timeout']);
        $this->assertSame('fix', $this->found($job)['n_plus_one']);
    }

    public function test_fewer_orders_fit_into_the_time(): void
    {
        $job = $this->review($this->sample('SendOrders1'), ['items' => 200])['jobs'][0];
        $this->assertArrayNotHasKey('timeout', $this->found($job));
    }

    public function test_a_kill_is_no_blocker_when_the_job_is_safe_to_rerun(): void
    {
        $job = $this->review($this->sample('RefundOrders2'), ['items' => 600])['jobs'][0];
        $this->assertSame(50, $job['load']['items'], 'limit(50) caps the run');
        $loose = str_replace('->limit(50)', '', $this->sample('RefundOrders2'));
        $this->assertSame('fix', $this->found($this->review($loose, ['items' => 600])['jobs'][0])['timeout']);
    }

    public function test_paging_over_the_column_it_changes_skips_every_other_page(): void
    {
        $job = $this->review($this->sample('SendOrders2'), ['items' => 600])['jobs'][0];
        // Pages of 100 at offsets 0, 100, 200 of a list that shrinks by 100 each time: 300 done, 300 skipped.
        $f = array_values(array_filter($job['findings'], fn ($f) => $f['id'] === 'chunk'))[0];
        $this->assertStringContainsString('300 of 600', $f['text']);

        $byId = str_replace('->chunk(', '->chunkById(', $this->sample('SendOrders2'));
        $this->assertArrayNotHasKey('chunk', $this->found($this->review($byId)['jobs'][0]));
    }

    public function test_a_query_without_an_index_reads_the_table(): void
    {
        $facts = ['tables' => "orders: 1800000 rows\nwallet_entries: 10 rows, unique order_id"];
        $job = $this->review($this->sample('SendOrders1'), $facts)['jobs'][0];
        $this->assertSame('fix', $this->found($job)['scan']);
        $this->assertArrayNotHasKey('scan', $this->found($this->review($this->sample('SendOrders1'))['jobs'][0]));
    }

    public function test_other_missing_failure_paths(): void
    {
        $one = $this->found($this->review($this->sample('SendOrders1'))['jobs'][0]);
        $two = $this->found($this->review($this->sample('SendOrders2'))['jobs'][0]);
        $this->assertSame('stop', $one['lost']);
        $this->assertSame('stop', $one['twice']);
        $this->assertArrayHasKey('no_timeout', $one);
        $this->assertArrayNotHasKey('no_timeout', $two);
        $this->assertSame('fix', $two['call_in_transaction']);
        $this->assertSame('fix', $two['blocks_the_rest']);
        $this->assertArrayNotHasKey('blocks_the_rest', $one);
    }

    public function test_a_second_worker_comes_by_itself_when_the_queue_gives_the_job_out_again(): void
    {
        $f = fn (array $facts) => $this->found($this->review($this->sample('SendOrders1'), $facts)['jobs'][0]);
        $this->assertSame('stop', $f(['items' => 600, 'timeout' => 120, 'retryAfter' => 90])['given_out_twice']);
        $this->assertArrayNotHasKey('given_out_twice', $f(['items' => 600, 'timeout' => 60, 'retryAfter' => 90]));
    }

    public function test_600_real_orders_need_the_queries_the_estimate_names(): void
    {
        foreach (['SendOrders1' => 600, 'SendOrders2' => 300] as $id => $sent) {
            $class = "Samples\\$id\\SendPaidOrdersToSupplier";
            Bench::run($class, 'none', 0, false);
            $row = collect(DB::table('orders')->first())->except('id')->put('status', 'paid')->all();
            DB::table('orders')->delete();
            DB::table('orders')->insert(array_fill(0, 600, $row));
            DB::enableQueryLog();
            (new $class)->handle();
            $asked = count(DB::getQueryLog());

            $this->assertSame($sent, Order::where('status', 'sent')->count());
            $load = $this->review($this->sample($id), ['items' => 600])['jobs'][0]['load'];
            $this->assertSame($sent, $load['calls']);
            // chunk() asks once more to learn that the list has ended.
            $this->assertSame($asked, $load['queries'] + ($id === 'SendOrders2' ? 1 : 0));
        }
    }

    public function test_a_run_that_skips_orders_is_not_also_called_too_slow(): void
    {
        $job = $this->review($this->sample('SendOrders2'), ['items' => 600])['jobs'][0];
        // 3 pages with their merchants = 6 queries. 300 orders with 1 call and 2 queries = 184 ms each.
        $this->assertSame(6 * 2 + 300 * 184, $job['load']['ms']);
        $this->assertArrayNotHasKey('timeout', $this->found($job));
        $this->assertArrayHasKey('chunk', $this->found($job));
    }
}
