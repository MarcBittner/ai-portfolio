<?php

namespace App;

use Illuminate\Support\Facades\DB;

/** What each guard would have seen at the moment of a signup, worked out in the database. */
final class Features
{
    /** Creates $into from $signups. A form's usual hour is learnt only from signups before $learnUntil. */
    public static function build(string $signups, string $into, ?string $learnUntil = null, string $kind = 'TABLE', string $end = ''): void
    {
        $levels = [];
        foreach (Guards::ALL as $key => $guard) {
            $levels[] = "{$guard['sql']} AS l_$key";
        }
        $levels = implode(', ', $levels);
        $learn = $learnUntil === null ? '' : 'WHERE at < '.DB::getPdo()->quote($learnUntil).'::timestamptz';
        // Attempts count toward a window whether or not a guard would have stopped them,
        // because a guard sees every attempt.
        DB::unprepared(<<<SQL
            CREATE $kind $into $end AS
            WITH hours AS (
                SELECT form, date_trunc('hour', at) AS hour, count(*) AS n FROM $signups $learn GROUP BY 1, 2
            ), usual AS (
                SELECT form, greatest(3, percentile_cont(0.5) WITHIN GROUP (ORDER BY n)) AS per_hour FROM hours GROUP BY 1
            ), seen AS (
                SELECT s.*,
                    count(*) OVER (PARTITION BY s.form, s.network ORDER BY s.at
                        RANGE BETWEEN INTERVAL '10 minutes' PRECEDING AND CURRENT ROW) AS net_n,
                    count(*) OVER (PARTITION BY s.form ORDER BY s.at
                        RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW) / coalesce(u.per_hour, 3) AS surge,
                    (SELECT count(DISTINCT o.form) FROM $signups o
                        WHERE o.address = s.address AND o.at BETWEEN s.at - INTERVAL '1 hour' AND s.at) AS addr_n
                FROM $signups s LEFT JOIN usual u ON u.form = s.form
            )
            SELECT s.*, $levels FROM seen s
            SQL);
    }
}
