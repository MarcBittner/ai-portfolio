<?php

namespace Tests\Feature;

use Illuminate\Support\Facades\DB;
use Tests\TestCase;

class PartnerApiTest extends TestCase
{
    public function test_a_resent_request_returns_the_same_case(): void
    {
        $first = $this->submit()->assertCreated()->assertJsonPath('replayed', false);
        $again = $this->submit()->assertOk()->assertJsonPath('replayed', true);

        $this->assertSame($first->json('data.id'), $again->json('data.id'));
        $this->assertSame(1, DB::table('cases')->where('external_ref', 'NS-5001')->count());
    }

    public function test_a_reused_key_with_a_different_body_is_refused(): void
    {
        $this->submit()->assertCreated();
        $this->submit(['medication' => 'Finasteride 1 mg'] + self::CASE_BODY)->assertStatus(409);
    }

    public function test_the_same_external_ref_under_a_new_key_is_refused(): void
    {
        $this->submit()->assertCreated();
        $this->submit(key: 'key-2')->assertStatus(409);
    }

    public function test_bad_input_and_missing_keys_are_rejected(): void
    {
        $this->submit(['state' => 'california'] + self::CASE_BODY)->assertStatus(422);
        $this->submit(key: '')->assertStatus(422);
        $this->submit(partner: 'nope')->assertStatus(401);
    }

    public function test_a_partner_cannot_read_another_partners_case(): void
    {
        $id = $this->submit()->json('data.id');

        $this->getJson("/api/v1/cases/$id", ['X-Partner-Key' => 'demo-skin'])->assertOk();
        $this->getJson("/api/v1/cases/$id", ['X-Partner-Key' => 'demo-weight'])->assertNotFound();
    }

    public function test_listing_pages_by_id(): void
    {
        $first = $this->getJson('/api/v1/cases?limit=5', ['X-Partner-Key' => 'demo-skin'])->assertOk();
        $next = $this->getJson('/api/v1/cases?limit=5&after='.$first->json('next_after'), ['X-Partner-Key' => 'demo-skin']);

        $this->assertGreaterThan($first->json('next_after'), $next->json('data.0.id'));
    }

    public function test_the_queue_query_uses_the_partial_index(): void
    {
        $plan = $this->getJson('/api/v1/query-plan')->assertOk();

        $plan->assertJsonPath('with_index.index', 'cases_waiting_idx');
        $plan->assertJsonPath('index_scans_off.index', null);
        $this->assertGreaterThan(1000, $plan->json('index_scans_off.rows_thrown_away'));
    }
}
