<?php

namespace App\Jobs;

use App\Guards;
use App\Sample;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Support\Facades\DB;

/** Sends Monday's signups through the chosen guards, a quarter of an hour at a time. */
final class RunMonday implements ShouldQueue
{
    use Queueable;

    public const STEPS = 96;

    // The stop rule: enough people held, enough let through to judge by, and half of those confirmed.
    public const HELD = 10;

    public const LET_THROUGH = 3;

    public const CONFIRMED = 0.5;

    // Minutes a person gets to press the link before no answer counts against the network.
    public const WAIT = 15;

    public int $tries = 5;

    public function __construct(public readonly string $run) {}

    public function handle(): void
    {
        while (DB::transaction(fn () => $this->step())) {
        }
    }

    /** Decisions, exceptions and the step number are saved together, so a new worker goes on where the last one stopped. */
    private function step(): bool
    {
        $run = DB::table('runs')->where('id', $this->run)->lockForUpdate()->first();
        if ($run === null || $run->step >= self::STEPS) {
            return false;
        }
        $pick = json_decode($run->pick, true);
        $reach = [];
        foreach ($pick as $guard => $setting) {
            $reach[$guard] = Guards::reach($guard, $setting);
        }
        $open = DB::table('exceptions')->where('run_id', $run->id)->get()->mapWithKeys(fn ($e) => ["$e->form/$e->network" => true]);
        $from = strtotime(Sample::MONDAY) + $run->step * 900;
        $rows = DB::select('SELECT * FROM sample_features WHERE at >= to_timestamp(?) AND at < to_timestamp(?) ORDER BY at, id', [$from, $from + 900]);
        $made = [];
        foreach ($rows as $s) {
            [$state, $guard] = self::decide($s, $reach, $run->give_up, isset($open["$s->form/$s->network"]));
            $made[] = ['run_id' => $run->id, 'signup_id' => $s->id, 'form' => $s->form, 'state' => $state, 'guard' => $guard];
        }
        DB::table('decisions')->insert($made);
        $this->stopRule($run->id, $from + 900);
        DB::table('runs')->where('id', $run->id)->update(['step' => $run->step + 1]);

        return true;
    }

    /** @return array{string, ?string} what happens to one signup, and which guard did it */
    public static function decide(object $s, array $reach, float $giveUp, bool $excepted): array
    {
        foreach (['address', 'hidden', 'fast', 'network'] as $guard) {
            if ($s->{"l_$guard"} >= $reach[$guard] && ! ($guard === 'network' && $excepted)) {
                return ['blocked', $guard];
            }
        }
        if ($s->l_surge >= $reach['surge']) {
            // The same person decides the same way in every run.
            $passes = $s->outcome === 'confirmed' && crc32("check-$s->id") % 1000 >= $giveUp * 1000;

            return $passes ? ['sent', null] : ['left', 'surge'];
        }

        return ['sent', null];
    }

    /**
     * People behind one busy network look like a bot to the network limit. The first few were let through,
     * and their answers tell: bots do not press the link in the email.
     */
    private function stopRule(string $run, int $now): void
    {
        DB::insert(<<<'SQL'
            INSERT INTO exceptions (run_id, form, network, at, confirmed, let_through)
            SELECT CAST(:run AS uuid), form, network, to_timestamp(:now), confirmed, judged
            FROM (
                SELECT form, network, count(*) FILTER (WHERE held) AS held, count(*) FILTER (WHERE yes) AS confirmed,
                    count(*) FILTER (WHERE yes OR waited) AS judged
                FROM (
                    SELECT d.form, s.network, d.guard IS NOT DISTINCT FROM 'network' AS held,
                        d.state = 'sent' AND s.outcome = 'confirmed' AND s.at + s.answered_after * INTERVAL '1 minute' <= to_timestamp(:now) AS yes,
                        d.state = 'sent' AND s.at <= to_timestamp(:now) - :wait * INTERVAL '1 minute' AS waited
                    FROM decisions d JOIN signups s ON s.id = d.signup_id WHERE d.run_id = CAST(:run AS uuid)
                ) each
                GROUP BY form, network
            ) counted
            WHERE held >= :held AND judged >= :let AND confirmed >= CAST(:share AS float) * judged
            ON CONFLICT DO NOTHING
            SQL, ['now' => $now, 'wait' => self::WAIT, 'run' => $run, 'held' => self::HELD, 'let' => self::LET_THROUGH, 'share' => self::CONFIRMED]);
    }
}
