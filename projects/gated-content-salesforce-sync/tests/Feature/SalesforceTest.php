<?php

namespace Tests\Feature;

use App\Leads\LeadSync;
use App\Models\Lead;
use App\Salesforce\HttpSalesforce;
use App\Salesforce\SalesforceError;
use Illuminate\Support\Facades\Http;
use Tests\TestCase;

class SalesforceTest extends TestCase
{
    private function syncThrough(\Illuminate\Http\Client\ResponseSequence $responses): Lead
    {
        Http::fake(['org.example/*' => $responses]);

        return (new LeadSync(new HttpSalesforce('https://org.example', 't', 'v62.0')))->sync(Lead::where('status', 'synced')->first());
    }

    public function test_a_locked_row_is_retried_and_then_succeeds(): void
    {
        $lead = $this->syncThrough(Http::sequence()
            ->push([['errorCode' => 'UNABLE_TO_LOCK_ROW', 'message' => 'locked']], 400)
            ->push(['id' => '00QREAL', 'success' => true], 201));

        $this->assertSame(['synced', '00QREAL'], [$lead->status, $lead->salesforce_id]);
        Http::assertSentCount(2);
        Http::assertSent(fn ($r) => $r->method() === 'PATCH' && str_contains($r->url(), '/sobjects/Lead/Campaign_Key__c/'));
    }

    public function test_a_validation_error_is_not_retried_and_becomes_a_ticket(): void
    {
        $lead = $this->syncThrough(Http::sequence()->push([['errorCode' => 'REQUIRED_FIELD_MISSING', 'message' => 'missing', 'fields' => ['Company']]], 400));

        $this->assertSame(['failed', 'Company'], [$lead->status, $lead->error_field]);
        Http::assertSentCount(1);
    }

    public function test_an_outage_stops_after_three_attempts(): void
    {
        $lead = $this->syncThrough(Http::sequence()->pushStatus(503)->pushStatus(503)->pushStatus(503));

        $this->assertSame(['failed', 'SERVER_UNAVAILABLE'], [$lead->status, $lead->error_code]);
        $this->assertTrue((new SalesforceError('SERVER_UNAVAILABLE', ''))->isTransient());
        Http::assertSentCount(3);
    }
}
