<?php

namespace Tests\Feature;

use App\Services\Updates;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

class DeliveryTest extends TestCase
{
    public function test_a_lost_reply_is_resent_and_the_pharmacy_keeps_one_order(): void
    {
        $rx = $this->approveFirst('reply_lost');
        $this->assertSame('retrying', $rx->status);

        $this->postJson("/api/v1/prescriptions/{$rx->id}/retry")->assertOk()->assertJsonPath('data.status', 'sent');

        $this->assertSame(1, DB::table('pharmacy_inbox')->count());
        $this->assertSame(2, DB::table('pharmacy_inbox')->value('times_received'));
    }

    public function test_the_retry_command_sends_only_what_is_due(): void
    {
        $rx = $this->approveFirst('down');
        $this->postJson('/api/v1/demo/pharmacy-mode', ['mode' => 'ok']);

        $this->artisan('deliveries:retry')->expectsOutput('0 retried');
        $this->travel(3)->minutes();
        DB::table('prescriptions')->where('id', $rx->id)->update(['next_attempt_at' => now()->subMinute()]);
        $this->artisan('deliveries:retry')->expectsOutput('1 retried');

        $this->assertSame('sent', DB::table('prescriptions')->value('status'));
    }

    public function test_after_five_failures_a_person_takes_over(): void
    {
        $rx = $this->approveFirst('down');
        foreach (range(2, 5) as $_) {
            $this->postJson("/api/v1/prescriptions/{$rx->id}/retry")->assertOk();
        }

        $this->assertSame('needs_person', DB::table('prescriptions')->value('status'));
        $this->assertSame(5, DB::table('incidents')->where('fingerprint', 'unavailable')->value('occurrences'));
    }

    public function test_a_rejection_is_not_retried(): void
    {
        $rx = $this->approveFirst('reject');
        $this->postJson("/api/v1/prescriptions/{$rx->id}/retry")->assertOk();

        $this->assertSame(1, DB::table('delivery_attempts')->count());
        $this->assertSame('rejected', DB::table('prescriptions')->value('status'));
    }

    public function test_a_case_cannot_be_approved_twice_or_by_an_unlicensed_clinician(): void
    {
        $florida = DB::table('cases')->where('external_ref', 'HW-9027')->value('id');
        $this->postJson("/api/v1/cases/$florida/approve", ['clinician_id' => 1])->assertStatus(422);
        $this->postJson("/api/v1/cases/$florida/approve", ['clinician_id' => 2])->assertOk();
        $this->postJson("/api/v1/cases/$florida/approve", ['clinician_id' => 2])->assertStatus(409);

        $this->assertSame(1, DB::table('prescriptions')->count());
    }

    public function test_repeated_and_late_pharmacy_updates_never_move_status_backwards(): void
    {
        $rx = $this->approveFirst();
        $send = fn (string $type) => $this->postJson('/api/v1/demo/pharmacy-update', ['prescription_id' => $rx->id, 'type' => $type]);

        $send('shipped')->assertJsonPath('result', 'applied');
        $send('filled')->assertJsonPath('result', 'stale_ignored')->assertJsonPath('status', 'shipped');
        $send('shipped')->assertJsonPath('result', 'duplicate_ignored');
    }

    public function test_a_webhook_needs_a_valid_signature(): void
    {
        $rx = $this->approveFirst();
        $body = json_encode(['event_id' => 'e1', 'message_id' => $rx->message_id, 'type' => 'filled']);
        $post = fn (string $signature) => $this->call('POST', '/api/v1/webhooks/pharmacy', [], [], [],
            ['HTTP_X_PHARMACY_SIGNATURE' => $signature, 'HTTP_ACCEPT' => 'application/json', 'CONTENT_TYPE' => 'application/json'], $body);

        $post('wrong')->assertStatus(401);
        $this->assertSame('sent', DB::table('prescriptions')->value('status'));
        $post(Updates::sign($body))->assertOk()->assertJsonPath('result', 'applied');
    }
}
