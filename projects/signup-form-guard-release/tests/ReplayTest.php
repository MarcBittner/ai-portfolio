<?php

namespace Tests;

use App\Guards;
use App\Sample;
use Illuminate\Support\Facades\DB;
use PHPUnit\Framework\Attributes\DataProvider;

/** The expected figures were worked out by hand from the few rows in each test. */
final class ReplayTest extends TestCase
{
    private function ask(array $more): array
    {
        return $this->postJson('/api/replay', [...self::RULES, ...$more])->assertOk()->json();
    }

    private function with(array $pick, array $own, array $rules = []): array
    {
        return $this->ask([...$own, ...$rules, 'pick' => [...self::OFF, ...$pick]])['pickScore'];
    }

    public function test_the_network_limit_counts_ten_minutes_back_on_one_form(): void
    {
        $own = $this->own([
            [0, 0, 'n', 'a', 9, false, 'confirmed'], [4, 0, 'n', 'b', 9, false, 'confirmed'], [8, 0, 'n', 'c', 9, false, 'confirmed'],
            [10, 0, 'n', 'd', 9, false, 'confirmed'],  // 0, 4, 8 and 10: number four
            [10.5, 0, 'n', 'e', 9, false, 'confirmed'], // 4, 8, 10 and 10.5: number four again
            [16, 0, 'n', 'f', 9, false, 'confirmed'],   // 8, 10, 10.5 and 16
            [30, 0, 'n', 'g', 9, false, 'confirmed'],   // alone
            [10, 1, 'n', 'h', 9, false, 'confirmed'], [10, 0, 'm', 'i', 9, false, 'confirmed'], // another form, another network
        ]);
        $this->assertEquals(3, $this->with(['network' => 3], $own)['lost']);
        $this->assertEquals(0, $this->with(['network' => 5], $own)['lost']);
    }

    public function test_one_address_is_counted_over_all_forms_in_the_last_hour(): void
    {
        $own = $this->own([
            [0, 0, 'n1', 'victim', 9, false, 'none'], [1, 0, 'n2', 'victim', 9, false, 'none'], [2, 1, 'n3', 'victim', 9, false, 'none'],
            [3, 2, 'n4', 'victim', 9, false, 'complained'], [4, 3, 'n5', 'victim', 9, false, 'complained'],
            [70, 4, 'n6', 'victim', 9, false, 'complained'], // an hour later: the count starts again
        ]);
        // Forms 1, 1, 2 pass; forms 3 and 4 are stopped; the last one passes.
        $s = $this->with(['address' => 3], $own);
        $this->assertEquals([4, 1], [$s['sent'], $s['complained']]);
        $this->assertEquals(3, $this->with(['address' => 5], $own)['complained']);
    }

    public function test_a_check_costs_the_share_who_leave_and_a_block_costs_everyone(): void
    {
        $rows = [];
        // Usual hour is at least 3, so signup number 9 within an hour is at three times the usual.
        for ($n = 0; $n < 13; $n++) {
            $rows[] = [$n, 0, "n$n", "a$n", $n === 12 ? 1.5 : 9, false, 'confirmed'];
        }
        $own = $this->own($rows);
        // The median hour is 13 here, so nothing is a surge.
        $this->assertEquals(0, $this->with(['surge' => 3], $own)['lost']);
        // Two more hours with one signup each: the median hour is 1, and 3 is the floor.
        $own = $this->own([...$rows, [200, 0, 'x', 'x', 9, false, 'confirmed'], [300, 0, 'y', 'y', 9, false, 'confirmed']]);
        // Numbers 9 to 13 meet the check: 5 * 0.2 = 1.
        $this->assertEqualsWithDelta(1.0, $this->with(['surge' => 3], $own, ['giveUp' => 0.2])['lost'], 1e-9);
        // Number 13 is also too fast, and a block wins: 4 * 0.2 + 1 = 1.8.
        $this->assertEqualsWithDelta(1.8, $this->with(['surge' => 3, 'fast' => 2], $own, ['giveUp' => 0.2])['lost'], 1e-9);
    }

    public function test_shares_are_of_the_emails_that_still_go_out(): void
    {
        $s = $this->with(['hidden' => 1], $this->own([
            [0, 0, 'a', 'a', 9, false, 'confirmed'], [20, 0, 'b', 'b', 9, false, 'none'], [40, 0, 'c', 'c', 9, false, 'bounced'], [60, 0, 'd', 'd', 9, false, 'complained'],
            [80, 0, 'e', 'e', 9, true, 'bounced'],
        ]));
        $this->assertEquals([4, 0.25, 0.25, false, 0.5], [$s['sent'], $s['bounceShare'], $s['complaintShare'], $s['ok'], $s['days']]);
    }

    public function test_the_advice_turns_away_fewest_people_among_those_that_keep_the_limits(): void
    {
        $rows = [];
        for ($n = 0; $n < 8; $n++) {
            $rows[] = [$n, 0, 'server', "s$n", 1, true, 'bounced'];
            $rows[] = [$n * 90, 1, "home$n", "p$n", $n < 2 ? 1.5 : 12, false, 'confirmed'];
        }
        $a = $this->ask($this->own($rows));
        // The hidden field and the fast rule both stop all bots in half a day. The fast rule would cost two people.
        $this->assertSame([...self::OFF, 'hidden' => 1], $a['advice']);
        $this->assertNull($a['next']);
        $this->assertSame(self::OFF, $this->ask([...$this->own($rows), 'days' => 0])['advice']);
        // If the hidden field took three days, two people would be the price of a quick answer.
        $slow = $this->ask([...$this->own($rows), 'days' => 0.5, 'guardDays' => [...self::RULES['guardDays'], 'hidden' => 3]]);
        $this->assertSame([...self::OFF, 'fast' => 2], $slow['advice']);
        $this->assertEquals(3, $slow['next']['days']);
    }

    public function test_the_story_of_the_sample(): void
    {
        $four = $this->ask([]);
        $this->assertSame([...self::OFF, 'network' => 3, 'address' => 3], $four['advice']);
        $this->assertTrue($four['adviceScore']['ok']);
        $this->assertFalse($four['nothing']['ok']);
        $this->assertSame('Design conference', $four['forms'][0]['name']);
        $this->assertEquals([125, 125], [$four['adviceScore']['lost'], $four['forms'][0]['lost']]);
        $this->assertEquals(5, $four['next']['days']);

        $five = $this->ask(['days' => 5]);
        $this->assertSame([...self::OFF, 'surge' => 5, 'address' => 3], $five['advice']);
        $this->assertLessThan(30, $five['adviceScore']['lost']);
        // When many people leave at a check, the check is no longer the kinder guard.
        $this->assertNotNull($this->ask(['days' => 5, 'giveUp' => 0.5])['advice']['network']);
        $this->assertFalse($this->ask(['days' => 2])['adviceScore']['ok']);
    }

    public function test_the_advice_is_the_best_of_every_set(): void
    {
        $answer = $this->ask(['days' => 5.5]);
        $rows = DB::select("SELECT * FROM sample_features WHERE at < '".Sample::MONDAY."'");
        $best = INF;
        foreach (Guards::combinations() as $pick) {
            if (Guards::days($pick, self::RULES['guardDays']) > 5.5) {
                continue;
            }
            [$sent, $lost, $bad] = [0, 0, ['bounced' => 0, 'complained' => 0]];
            // A second, plain reading of the rules, signup by signup and without levels.
            foreach ($rows as $s) {
                $blocked = $pick['hidden'] && $s->hidden || $pick['fast'] && $s->seconds < $pick['fast'] || $pick['network'] && $s->net_n > $pick['network'] || $pick['address'] && $s->addr_n >= $pick['address'];
                $gone = $blocked ? 1 : ($pick['surge'] && $s->surge >= $pick['surge'] ? ($s->outcome === 'confirmed' ? 0.08 : 1) : 0);
                $sent += 1 - $gone;
                if ($s->outcome === 'confirmed') {
                    $lost += $gone;
                } elseif ($s->outcome !== 'none') {
                    $bad[$s->outcome] += 1 - $gone;
                }
            }
            if ($bad['complained'] <= 0.003 * $sent && $bad['bounced'] <= 0.02 * $sent) {
                $best = min($best, $lost);
            }
        }
        $this->assertEqualsWithDelta($best, $answer['adviceScore']['lost'], 1e-6);
    }

    public static function wrong(): array
    {
        $row = [1, 0, 'n', 'a', 9, false, 'none'];

        return [
            'no days' => [['days' => null], 'days'], 'below zero' => [['days' => -1], 'between 0 and 50'], 'unknown setting' => [['pick' => [...self::OFF, 'network' => 4]], 'pick.network'],
            'missing guard' => [['pick' => ['network' => 3]], 'pick.hidden'], 'unknown guard' => [['pick' => [...self::OFF, 'x' => 1]], 'pick'],
            'no rows' => [['forms' => ['A'], 'rows' => []], 'rows'], 'too many rows' => [['forms' => ['A'], 'rows' => array_fill(0, 5001, $row)], 'At most 5000'],
            'short row' => [['forms' => ['A'], 'rows' => [$row, [1, 2]]], 'Signup 2'], 'unknown form' => [['forms' => ['A'], 'rows' => [[1, 1, 'n', 'a', 9, false, 'none']]], 'Signup 1'],
            'unknown answer' => [['forms' => ['A'], 'rows' => [[1, 0, 'n', 'a', 9, false, 'opened']]], 'Signup 1'], 'zero byte' => [['forms' => ['A'], 'rows' => [[1, 0, "n\0m", 'a', 9, false, 'none']]], 'Signup 1'],
        ];
    }

    #[DataProvider('wrong')]
    public function test_wrong_input_gets_a_sentence(array $more, string $says): void
    {
        $this->assertStringContainsString($says, $this->postJson('/api/replay', [...self::RULES, ...$more])->assertStatus(422)->json('reason'));
    }

    public function test_the_readers_own_rows_are_gone_after_the_answer(): void
    {
        $this->ask($this->own([[0, 0, 'n', 'secret-address', 9, false, 'none']]));
        $this->assertNull(DB::selectOne("SELECT to_regclass('own_signups') AS t")->t);
        $this->assertNull(DB::selectOne("SELECT to_regclass('own_features') AS t")->t);
    }

    public function test_the_signups_of_a_form_show_people_first(): void
    {
        $d = $this->postJson('/api/form', [...self::RULES, 'pick' => [...self::OFF, 'network' => 3], 'form' => 3])->assertOk()->json();
        $this->assertSame(['blocked', 'network', 'confirmed', 4], [$d['rows'][0]['state'], $d['rows'][0]['guard'], $d['rows'][0]['outcome'], $d['rows'][0]['inWindow']]);
        $this->postJson('/api/form', [...self::RULES, 'pick' => self::OFF, 'form' => 99])->assertStatus(422);
    }
}
