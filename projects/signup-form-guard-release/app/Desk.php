<?php

namespace App;

use App\Jobs\RunMonday;
use App\Jobs\SendHeld;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Http\Response;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Illuminate\Validation\Rule;

/** Every address of the app. A replay carries all it needs; only Monday's runs are kept, for two hours. */
final class Desk
{
    public const MAX_ROWS = 5000;

    public const MAX_FORMS = 200;

    public const GONE = 'This run is gone: it was older than two hours, or the server was restarted. Press Go live to start a new one.';

    public const OUTCOMES = ['confirmed', 'none', 'bounced', 'complained'];

    public function page(): Response
    {
        $file = public_path('app.html');
        abort_unless(is_file($file), 404, 'The page is not built. Run npm run build in web/.');

        return response(file_get_contents($file), 200, ['Content-Type' => 'text/html; charset=utf-8', 'Cache-Control' => 'no-cache']);
    }

    public function health(): JsonResponse
    {
        DB::select('SELECT 1');

        return response()->json(['ok' => true]);
    }

    public function replay(Request $request): JsonResponse
    {
        [$rules, $pick] = [$this->rules($request), $this->pick($request)];

        return $this->withSignups($request, function (string $features, string $where, array $names) use ($rules, $pick) {
            $replay = new Replay($features, $rules, $where);
            $advice = $replay->advise();
            $off = array_map(fn () => null, Guards::ALL);
            $used = $pick ?? $advice;
            $guards = [];
            foreach (Guards::ALL as $key => $guard) {
                $alone = [];
                foreach ($guard['settings'] as $setting) {
                    $s = $replay->score([...$off, $key => $setting]);
                    $none = $replay->score($off);
                    $alone[] = ['setting' => $setting, 'stopped' => $none['complained'] + $none['bounced'] - $s['complained'] - $s['bounced'], 'lost' => round($s['lost'], 1)];
                }
                $guards[] = ['key' => $key, 'name' => $guard['name'], 'what' => $guard['what'], 'days' => $rules['guardDays'][$key], 'alone' => $alone];
            }
            $forms = array_map(function (int $id) use ($replay, $used, $off, $names) {
                [$before, $after] = [$replay->score($off, $id), $replay->score($used, $id)];

                return ['id' => $id, 'name' => $names[$id], 'signups' => $before['signups'], 'confirmed' => $before['confirmed'],
                    'badBefore' => $before['complained'] + $before['bounced'], 'badAfter' => $after['complained'] + $after['bounced'], 'lost' => round($after['lost'], 1)];
            }, $replay->forms());
            usort($forms, fn ($a, $b) => [$b['lost'], $b['badBefore']] <=> [$a['lost'], $a['badBefore']]);

            return [
                'nothing' => $replay->score($off), 'advice' => $advice, 'adviceScore' => $replay->score($advice), 'reasons' => $replay->reasons($advice),
                'next' => $replay->next($advice), 'pick' => $used, 'pickScore' => $replay->score($used), 'guards' => $guards, 'forms' => $forms,
            ];
        });
    }

    /** The signups of one form, those of real people who were turned away first. */
    public function form(Request $request): JsonResponse
    {
        [$rules, $pick] = [$this->rules($request), $this->pick($request)];
        $form = $request->validate(['form' => 'required|integer|min:0'])['form'];
        abort_if($pick === null, 422, 'Say which guards are on.');
        $reach = array_map(fn ($k) => Guards::reach($k, $pick[$k]), array_combine(array_keys($pick), array_keys($pick)));

        return $this->withSignups($request, function (string $features, string $where, array $names) use ($form, $reach) {
            abort_unless(isset($names[$form]), 422, 'This form is not in the list.');
            $rows = [];
            foreach (DB::select("SELECT * FROM $features WHERE $where AND form = ? ORDER BY at, id", [$form]) as $s) {
                // With nobody passing the check, the answer says who met it.
                [$state, $guard] = Jobs\RunMonday::decide($s, $reach, 1.0, false);
                $rows[] = ['at' => gmdate('D H:i', strtotime($s->at)), 'network' => $s->network, 'address' => $s->address, 'seconds' => (float) $s->seconds, 'outcome' => $s->outcome,
                    'state' => $state, 'guard' => $guard, 'inWindow' => $s->net_n, 'surge' => round($s->surge, 1), 'forms' => $s->addr_n];
            }
            $rank = fn ($r) => ($r['state'] === 'sent' ? 2 : 0) + ($r['outcome'] === 'confirmed' ? 0 : 1);
            usort($rows, fn ($a, $b) => $rank($a) <=> $rank($b));

            return ['name' => $names[$form], 'total' => count($rows), 'stopped' => count(array_filter($rows, fn ($r) => $r['state'] !== 'sent')), 'rows' => array_slice($rows, 0, 60)];
        });
    }

    public function start(Request $request): JsonResponse
    {
        $pick = $this->pick($request);
        abort_if($pick === null, 422, 'Say which guards go live.');
        $giveUp = $request->validate(['giveUp' => 'required|numeric|between:0,1'])['giveUp'];
        DB::table('runs')->where('created_at', '<', now()->subHours(2))->delete();
        $id = (string) Str::uuid();
        DB::table('runs')->insert(['id' => $id, 'pick' => json_encode($pick), 'give_up' => $giveUp, 'created_at' => now()]);
        RunMonday::dispatch($id);

        return $this->run($id);
    }

    /** All figures of one answer are read at one moment, so they agree while the worker writes. */
    public function run(string $run): JsonResponse
    {
        return DB::transaction(function () use ($run) {
            DB::statement('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY');

            return $this->state($run);
        });
    }

    private function state(string $run): JsonResponse
    {
        $row = DB::table('runs')->where('id', $run)->first();
        abort_if($row === null, 404, self::GONE);
        $count = DB::selectOne(<<<'SQL'
            SELECT count(*) AS signups,
                count(*) FILTER (WHERE d.state <> 'sent') AS stopped,
                count(*) FILTER (WHERE d.state IN ('blocked', 'left') AND s.outcome = 'confirmed') AS lost,
                count(*) FILTER (WHERE d.state IN ('sent', 'released')) AS sent,
                count(*) FILTER (WHERE d.state IN ('sent', 'released') AND s.outcome = 'complained') AS complained,
                count(*) FILTER (WHERE d.state IN ('sent', 'released') AND s.outcome = 'bounced') AS bounced
            FROM decisions d JOIN signups s ON s.id = d.signup_id WHERE d.run_id = ?
            SQL, [$run]);
        $guards = DB::select("SELECT guard, count(*) AS n FROM decisions WHERE run_id = ? AND guard IS NOT NULL GROUP BY guard ORDER BY n DESC", [$run]);
        $exceptions = DB::select(<<<'SQL'
            SELECT e.form, f.name, e.network, to_char(e.at AT TIME ZONE 'UTC', 'HH24:MI') AS at, e.confirmed, e.let_through, e.release_asked,
                (SELECT count(*) FROM decisions d JOIN signups s ON s.id = d.signup_id
                    WHERE d.run_id = e.run_id AND d.form = e.form AND s.network = e.network AND d.guard = 'network') AS held,
                count(o.signup_id) AS handed, count(*) FILTER (WHERE o.recorded) AS recorded,
                coalesce(sum(m.asked) FILTER (WHERE m.asked > 1), 0) - count(*) FILTER (WHERE m.asked > 1) AS asked_again, count(m.signup_id) AS accepted
            FROM exceptions e JOIN forms f ON f.id = e.form
            LEFT JOIN (outbox o JOIN signups os ON os.id = o.signup_id) ON o.run_id = e.run_id AND o.form = e.form AND os.network = e.network
            LEFT JOIN mail_service m ON m.run_id = o.run_id AND m.signup_id = o.signup_id
            WHERE e.run_id = ? GROUP BY e.run_id, e.form, f.name, e.network, e.at, e.confirmed, e.let_through, e.release_asked ORDER BY e.at
            SQL, [$run]);

        // Busy networks that stay held, with the answers of the few that got through: the other side of the stop rule.
        $held = DB::select(<<<'SQL'
            SELECT f.name, s.network, count(*) FILTER (WHERE d.guard = 'network') AS held,
                count(*) FILTER (WHERE d.state = 'sent') AS let_through, count(*) FILTER (WHERE d.state = 'sent' AND s.outcome = 'confirmed') AS confirmed
            FROM decisions d JOIN signups s ON s.id = d.signup_id JOIN forms f ON f.id = d.form
            WHERE d.run_id = ? AND NOT EXISTS (SELECT 1 FROM exceptions e WHERE e.run_id = d.run_id AND e.form = d.form AND e.network = s.network)
            GROUP BY f.name, s.network HAVING count(*) FILTER (WHERE d.guard = 'network') >= ? ORDER BY held DESC, s.network LIMIT 6
            SQL, [$run, RunMonday::HELD]);

        return response()->json(['id' => $row->id, 'pick' => json_decode($row->pick), 'step' => $row->step, 'steps' => RunMonday::STEPS, 'count' => $count, 'guards' => $guards, 'exceptions' => $exceptions, 'held' => $held])
            ->header('Cache-Control', 'no-store');
    }

    public function release(Request $request, string $run): JsonResponse
    {
        $asked = $request->validate(['form' => 'required|integer', 'network' => 'required|string|max:60', 'kill' => 'required|boolean']);
        $key = ['run_id' => $run, 'form' => $asked['form'], 'network' => $asked['network']];
        $step = DB::table('runs')->where('id', $run)->value('step');
        abort_if($step === null, 404, self::GONE);
        abort_unless(DB::table('exceptions')->where($key)->exists(), 422, 'The stop rule has made no exception for this network.');
        abort_if($step < RunMonday::STEPS, 409, 'Monday is still running. Release when it is done.');
        // Only the press that changes the row starts a job, so a double press sends nothing twice.
        if (DB::table('exceptions')->where($key)->where('release_asked', false)->update(['release_asked' => true])) {
            SendHeld::dispatch($run, $asked['form'], $asked['network'], $asked['kill']);
        }

        return $this->run($run);
    }

    public function forget(string $run): JsonResponse
    {
        DB::table('runs')->where('id', $run)->delete();

        return response()->json(['ok' => true]);
    }

    private function rules(Request $request): array
    {
        $r = $request->validate([
            'days' => 'required|numeric|between:0,50', 'complaints' => 'required|numeric|between:0,1', 'bounces' => 'required|numeric|between:0,1',
            'giveUp' => 'required|numeric|between:0,1', 'guardDays' => 'required|array:'.implode(',', array_keys(Guards::ALL)),
            ...array_combine(array_map(fn ($k) => "guardDays.$k", array_keys(Guards::ALL)), array_fill(0, count(Guards::ALL), 'required|numeric|between:0,50')),
        ]);

        return $r;
    }

    /** @return ?array<string, ?int> */
    private function pick(Request $request): ?array
    {
        if ($request->input('pick') === null) {
            return null;
        }
        $rules = ['pick' => 'array:'.implode(',', array_keys(Guards::ALL))];
        foreach (Guards::ALL as $key => $guard) {
            $rules["pick.$key"] = ['present', 'nullable', 'integer', Rule::in($guard['settings'])];
        }
        $pick = $request->validate($rules)['pick'];

        return array_map(fn ($k) => $pick[$k] === null ? null : (int) $pick[$k], array_combine(array_keys(Guards::ALL), array_keys(Guards::ALL)));
    }

    /** Runs $work on the sample week, or on the reader's own signups in a table that is dropped when the answer is made. */
    private function withSignups(Request $request, callable $work): JsonResponse
    {
        if ($request->input('rows') === null) {
            return response()->json($work('sample_features', "at < '".Sample::MONDAY."'", Sample::FORMS));
        }
        $own = $request->validate([
            'forms' => 'required|array|list|min:1|max:'.self::MAX_FORMS, 'forms.*' => 'required|string|max:80',
            'rows' => 'required|array|list|min:1|max:'.self::MAX_ROWS,
        ], ['rows.max' => 'At most '.self::MAX_ROWS.' signups at once.', 'forms.max' => 'At most '.self::MAX_FORMS.' forms at once.']);
        $rows = [];
        foreach ($request->input('rows') as $n => $row) {
            $good = is_array($row) && array_is_list($row) && count($row) === 7 && is_int($row[0]) && $row[0] >= 0 && $row[0] < 4_102_444_800
                && is_int($row[1]) && isset($own['forms'][$row[1]]) && is_string($row[2]) && $row[2] !== '' && strlen($row[2]) <= 60 && is_string($row[3]) && $row[3] !== '' && strlen($row[3]) <= 60
                && (is_int($row[4]) || is_float($row[4])) && $row[4] >= 0 && $row[4] < 100_000 && is_bool($row[5]) && in_array($row[6], self::OUTCOMES, true)
                && ! str_contains($row[2].$row[3], "\0");
            abort_unless($good, 422, 'Signup '.($n + 1).' cannot be read.');
            $rows[] = ['id' => $n + 1, 'at' => gmdate('Y-m-d H:i:s+00', $row[0]), 'form' => $row[1], 'network' => $row[2], 'address' => $row[3], 'seconds' => $row[4], 'hidden' => $row[5], 'outcome' => $row[6]];
        }

        return DB::transaction(function () use ($rows, $own, $work) {
            DB::statement('CREATE TEMP TABLE own_signups (id int, form int, at timestamptz, network text, address text, seconds numeric, hidden boolean, outcome text) ON COMMIT DROP');
            DB::insert('INSERT INTO own_signups SELECT * FROM jsonb_to_recordset(?::jsonb) AS r(id int, form int, at timestamptz, network text, address text, seconds numeric, hidden boolean, outcome text)',
                [json_encode($rows, JSON_THROW_ON_ERROR | JSON_INVALID_UTF8_SUBSTITUTE)]);
            DB::statement('CREATE INDEX ON own_signups (address, at)');
            DB::statement('ANALYZE own_signups');
            DB::statement("SET LOCAL statement_timeout = '8s'");
            Features::build('own_signups', 'own_features', null, 'TEMP TABLE', 'ON COMMIT DROP');

            return response()->json($work('own_features', 'true', $own['forms']));
        });
    }
}
