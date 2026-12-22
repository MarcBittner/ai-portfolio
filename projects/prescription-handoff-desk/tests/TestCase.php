<?php

namespace Tests;

use App\Services\Seeder;
use Illuminate\Foundation\Testing\TestCase as BaseTestCase;
use Illuminate\Support\Facades\DB;

abstract class TestCase extends BaseTestCase
{
    protected const CASE_BODY = [
        'external_ref' => 'NS-5001', 'patient_ref' => 'pt-3001', 'state' => 'CA',
        'category' => 'Dermatology', 'medication' => 'Tretinoin 0.025% cream',
    ];

    protected function setUp(): void
    {
        parent::setUp();
        app(Seeder::class)->run(config('demo.history'));
    }

    protected function submit(array $body = self::CASE_BODY, string $key = 'key-1', string $partner = 'demo-skin')
    {
        return $this->postJson('/api/v1/cases', $body, ['X-Partner-Key' => $partner, 'Idempotency-Key' => $key]);
    }

    protected function approveFirst(string $mode = 'ok'): object
    {
        $this->postJson('/api/v1/demo/pharmacy-mode', ['mode' => $mode])->assertOk();
        $id = DB::table('cases')->where('external_ref', 'NS-4411')->value('id');
        $this->postJson("/api/v1/cases/$id/approve", ['clinician_id' => 1])->assertOk();

        return DB::table('prescriptions')->where('case_id', $id)->first();
    }
}
