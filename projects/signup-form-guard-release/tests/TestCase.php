<?php

namespace Tests;

use Illuminate\Contracts\Console\Kernel;
use Illuminate\Foundation\Testing\TestCase as Base;
use Illuminate\Support\Facades\DB;

abstract class TestCase extends Base
{
    private static bool $made = false;

    protected const OFF = ['hidden' => null, 'fast' => null, 'network' => null, 'surge' => null, 'address' => null];

    protected const RULES = ['days' => 4, 'complaints' => 0.003, 'bounces' => 0.02, 'giveUp' => 0.08, 'guardDays' => ['hidden' => 0.5, 'fast' => 0.5, 'network' => 1, 'surge' => 2, 'address' => 3]];

    public function createApplication()
    {
        $app = require __DIR__.'/../bootstrap/app.php';
        $app->make(Kernel::class)->bootstrap();

        return $app;
    }

    protected function setUp(): void
    {
        parent::setUp();
        if (! self::$made) {
            $this->artisan('migrate:fresh', ['--force' => true])->run();
            DB::statement('DROP TABLE IF EXISTS sample_features');
            $this->artisan('sample:store')->run();
            self::$made = true;
        }
        DB::table('runs')->delete();
        DB::table('jobs')->delete();
    }

    /** Signups as the page sends them: minute, form, network, address, seconds, hidden, outcome. */
    protected function own(array $rows, array $forms = ['A', 'B', 'C', 'D', 'E', 'F']): array
    {
        return ['forms' => $forms, 'rows' => array_map(fn ($r) => [1_772_442_000 + (int) round($r[0] * 60), ...array_slice($r, 1)], $rows)];
    }
}
