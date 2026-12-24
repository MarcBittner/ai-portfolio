<?php

namespace Tests;

use App\Desk;
use App\Guards;
use App\Jobs\RunMonday;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Symfony\Component\Process\Exception\ProcessSignaledException;
use Symfony\Component\Process\Process;

/** Runs go through the real queue and a real worker process. */
final class RunTest extends TestCase
{
    private const NETWORK = ['hidden' => null, 'fast' => null, 'network' => 3, 'surge' => null, 'address' => 3];

    private const SURGE = ['hidden' => null, 'fast' => null, 'network' => null, 'surge' => 5, 'address' => 3];

    private function work(): int
    {
        $worker = new Process([PHP_BINARY, 'artisan', 'queue:work', '--stop-when-empty', '--sleep=0', '--tries=5'], base_path());
        try {
            return $worker->run();
        } catch (ProcessSignaledException $e) {
            return 128 + $e->getSignal();
        }
    }

    private function monday(array $pick): array
    {
        $id = $this->postJson('/api/runs', ['pick' => $pick, 'giveUp' => 0.08])->assertOk()->json('id');
        $this->work();

        return $this->getJson("/api/runs/$id")->assertOk()->json();
    }

    public function test_the_stop_rule_frees_people_and_keeps_bots_held(): void
    {
        $run = $this->monday(self::NETWORK);
        $this->assertSame([96, 1], [$run['step'], count($run['exceptions'])]);
        $e = $run['exceptions'][0];
        $this->assertSame(['Careers webinar', 'campus-wifi'], [$e['name'], $e['network']]);
        $this->assertGreaterThanOrEqual(10, $e['held']);
        $this->assertGreaterThanOrEqual($e['let_through'] / 2, $e['confirmed']);
        $this->assertContains('server-7', array_column($run['held'], 'network'));
        foreach ($run['held'] as $held) {
            $this->assertSame(0, $held['confirmed']);
        }
        // From the exception on, nobody on that network is held.
        $late = DB::selectOne("SELECT count(*) AS n FROM decisions d JOIN signups s ON s.id = d.signup_id
            WHERE d.guard = 'network' AND s.network = 'campus-wifi' AND s.at >= (SELECT at FROM exceptions)");
        $this->assertSame(0, $late->n);
    }

    public function test_the_stop_rule_counts_everybody_let_through_even_before_they_answer(): void
    {
        $id = $this->postJson('/api/runs', ['pick' => self::NETWORK, 'giveUp' => 0.08])->json('id');
        DB::beginTransaction();
        // One network on one form: 3 confirmed after a minute, 5 got the email just now, 10 are held.
        $now = strtotime('2026-03-09 12:00:00 UTC');
        for ($n = 0; $n < 18; $n++) {
            $row = ['id' => 900_000 + $n, 'form' => 1, 'at' => gmdate('Y-m-d H:i:s+00', $now - 300), 'network' => 'mixed', 'address' => "m$n", 'seconds' => 9, 'hidden' => false,
                'outcome' => $n < 3 ? 'confirmed' : 'none', 'answered_after' => $n < 3 ? 1 : null];
            DB::table('signups')->insert($row);
            DB::table('decisions')->insert(['run_id' => $id, 'signup_id' => $row['id'], 'form' => 1, 'state' => $n < 8 ? 'sent' : 'blocked', 'guard' => $n < 8 ? null : 'network']);
        }
        $rule = new \ReflectionMethod(RunMonday::class, 'stopRule');
        $rule->invoke(new RunMonday($id), $id, $now);
        $tooFew = DB::table('exceptions')->count();
        // A fourth of the eight confirms: exactly half.
        DB::table('signups')->where('id', 900_003)->update(['outcome' => 'confirmed', 'answered_after' => 2]);
        $rule->invoke(new RunMonday($id), $id, $now);
        $half = DB::table('exceptions')->first();
        DB::rollBack();
        $this->assertSame(0, $tooFew, '3 of 8 is less than half');
        $this->assertSame([4, 8], [$half->confirmed, $half->let_through]);
    }

    public function test_a_run_that_is_gone_says_so_on_release_too(): void
    {
        $this->postJson('/api/runs/'.Str::uuid().'/release', ['form' => 13, 'network' => 'campus-wifi', 'kill' => false])->assertStatus(404)
            ->assertJson(['reason' => Desk::GONE]);
    }

    public function test_a_check_needs_no_exception(): void
    {
        $run = $this->monday(self::SURGE);
        $this->assertSame([], $run['exceptions']);
        $this->assertLessThan(15, $run['count']['lost']);
        $this->assertSame($run['count']['signups'], $run['count']['sent'] + $run['count']['stopped']);
    }

    public function test_a_worker_killed_halfway_sends_nothing_twice_and_forgets_nobody(): void
    {
        $run = $this->monday(self::NETWORK);
        $e = $run['exceptions'][0];
        $ask = ['form' => $e['form'], 'network' => $e['network'], 'kill' => true];
        $this->postJson("/api/runs/{$run['id']}/release", $ask)->assertOk();
        $this->postJson("/api/runs/{$run['id']}/release", $ask)->assertOk();
        $this->assertSame(1, DB::table('jobs')->count(), 'a double press starts one job');

        $this->assertSame(137, $this->work(), 'the worker was killed');
        $half = $this->getJson("/api/runs/{$run['id']}")->json('exceptions.0');
        $this->assertSame([$half['recorded'] + 1, $half['recorded'] + 1], [$half['handed'], $half['accepted']], 'one email left and nobody wrote it down');
        $this->assertLessThan($e['held'], $half['handed']);

        sleep(5);
        $this->assertSame(0, $this->work());
        $done = $this->getJson("/api/runs/{$run['id']}")->json();
        $end = $done['exceptions'][0];
        $this->assertSame([$e['held'], $e['held'], 1], [$end['recorded'], $end['accepted'], $end['asked_again']]);
        $this->assertSame(0, DB::table('jobs')->count());
        $this->assertSame($run['count']['sent'] + $e['held'], $done['count']['sent']);
    }

    public function test_one_answer_shows_one_moment_while_the_worker_writes(): void
    {
        $run = $this->monday(self::NETWORK);
        $e = $run['exceptions'][0];
        $this->postJson("/api/runs/{$run['id']}/release", ['form' => $e['form'], 'network' => $e['network'], 'kill' => false])->assertOk();
        // The worker sends all held emails between the first count of this answer and the next one.
        $worked = false;
        DB::listen(function ($query) use (&$worked) {
            if (! $worked && str_contains($query->sql, 'AS signups')) {
                $worked = true;
                $this->work();
            }
        });
        $during = $this->getJson("/api/runs/{$run['id']}")->json();
        $this->assertTrue($worked);
        $this->assertSame($run['count']['sent'] + $during['exceptions'][0]['recorded'], $during['count']['sent']);
        $after = $this->getJson("/api/runs/{$run['id']}")->json();
        $this->assertSame([$e['held'], $run['count']['sent'] + $e['held']], [$after['exceptions'][0]['recorded'], $after['count']['sent']]);
    }

    public function test_two_visitors_do_not_meet(): void
    {
        $one = $this->monday(self::NETWORK);
        $two = $this->monday(self::SURGE);
        $this->deleteJson("/api/runs/{$two['id']}")->assertOk();
        $this->getJson("/api/runs/{$two['id']}")->assertStatus(404);
        $this->assertSame($one['count'], $this->getJson("/api/runs/{$one['id']}")->json('count'));
        $e = $one['exceptions'][0];
        $this->postJson("/api/runs/{$two['id']}/release", ['form' => $e['form'], 'network' => $e['network'], 'kill' => false])->assertStatus(404);
    }

    public function test_a_run_that_was_cut_off_goes_on_where_it_stopped(): void
    {
        $whole = $this->monday(self::NETWORK);
        $id = $this->postJson('/api/runs', ['pick' => self::NETWORK, 'giveUp' => 0.08])->json('id');
        $step = new \ReflectionMethod(RunMonday::class, 'step');
        for ($n = 0; $n < 45; $n++) {
            DB::transaction(fn () => $step->invoke(new RunMonday($id)));
        }
        $this->work();
        $this->assertSame($whole['count'], $this->getJson("/api/runs/$id")->json('count'));
    }

    public function test_release_waits_for_the_end_of_monday_and_for_an_exception(): void
    {
        $id = $this->postJson('/api/runs', ['pick' => self::NETWORK, 'giveUp' => 0.08])->json('id');
        $this->postJson("/api/runs/$id/release", ['form' => 13, 'network' => 'campus-wifi', 'kill' => false])->assertStatus(422);
        DB::table('exceptions')->insert(['run_id' => $id, 'form' => 13, 'network' => 'campus-wifi', 'at' => now(), 'confirmed' => 3, 'let_through' => 3]);
        $this->postJson("/api/runs/$id/release", ['form' => 13, 'network' => 'campus-wifi', 'kill' => false])->assertStatus(409);
    }

    public function test_old_runs_are_deleted(): void
    {
        $run = $this->monday(self::SURGE);
        DB::table('runs')->update(['created_at' => now()->subHours(3)]);
        $this->postJson('/api/runs', ['pick' => self::SURGE, 'giveUp' => 0])->assertOk();
        $this->getJson("/api/runs/{$run['id']}")->assertStatus(404);
        $this->assertSame(0, DB::table('decisions')->count());
    }

    public function test_health_and_unknown_addresses(): void
    {
        $this->get('/health')->assertOk()->assertJson(['ok' => true]);
        $this->getJson('/api/nothing')->assertStatus(404);
        $this->assertCount(5 * 2 * 4 * 4 * 3, Guards::combinations());
    }
}
