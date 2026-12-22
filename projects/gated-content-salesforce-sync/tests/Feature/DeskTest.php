<?php

namespace Tests\Feature;

use App\Models\Lead;
use Tests\TestCase;

class DeskTest extends TestCase
{
    public function test_seeded_desk_shows_which_sponsorship_is_behind_because_of_tickets(): void
    {
        $desk = $this->getJson('/api/desk')->assertOk()->json();
        $first = $desk['sponsorships'][0];

        $this->assertSame(['Northwind Security', 26, 6, 'behind: tickets'], [$first['sponsor'], $first['delivered'], $first['stuck'], $first['state']]);
        $this->assertCount(7, $desk['tickets']);
        $this->assertContains('INVALID_OR_NULL_FOR_RESTRICTED_PICKLIST', array_column($desk['tickets'], 'error_code'));
    }

    public function test_only_ad_ops_can_fix_a_ticket_reset_or_edit_content(): void
    {
        $lead = Lead::where('status', 'failed')->first();

        $this->postJson("/api/leads/{$lead->id}/fix", [])->assertForbidden();
        $this->postJson('/api/reset')->assertForbidden();
        $this->putJson('/api/articles/1', [])->assertForbidden();
    }

    public function test_fixing_the_bad_field_sends_the_lead_and_closes_the_ticket(): void
    {
        $this->postJson('/api/login/demo-staff')->assertOk();
        $lead = Lead::where('state', 'California')->firstOrFail();
        $body = $lead->only('last_name', 'organisation', 'job_function');

        $this->postJson("/api/leads/{$lead->id}/fix", $body + ['state' => 'CA'])->assertOk()->assertJsonPath('status', 'synced');

        $this->assertDatabaseHas('salesforce_leads', ['external_key' => $lead->campaign_key]);
        $this->assertSame(27, $this->getJson('/api/desk')->json('sponsorships.0.delivered'));
        $this->postJson("/api/leads/{$lead->id}/fix", $body + ['state' => 'CA'])->assertStatus(409);
    }

    public function test_a_fix_that_leaves_the_record_wrong_keeps_the_ticket_open(): void
    {
        $this->postJson('/api/login/demo-staff');
        $lead = Lead::where('organisation', '')->firstOrFail();

        $this->postJson("/api/leads/{$lead->id}/fix", ['organisation' => ''] + $lead->only('last_name', 'state', 'job_function'))
            ->assertOk()->assertJsonPath('status', 'failed')->assertJsonPath('error_code', 'REQUIRED_FIELD_MISSING');
    }

    public function test_reset_restores_the_tickets(): void
    {
        $this->postJson('/api/login/demo-staff');
        Lead::query()->delete();
        $this->postJson('/api/reset')->assertOk();

        $this->assertSame(7, Lead::where('status', 'failed')->count());
    }

    public function test_sample_campaigns_are_rebuilt_on_a_new_day_so_the_desk_reads_the_same(): void
    {
        $this->travel(3)->days();

        $this->getJson('/api/desk')->assertJsonPath('sponsorships.0.state', 'behind: tickets')->assertJsonPath('sponsorships.0.days_left', 6);
    }
}
