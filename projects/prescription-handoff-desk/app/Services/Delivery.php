<?php

namespace App\Services;

use Illuminate\Support\Facades\DB;

class Delivery
{
    public function __construct(private Pharmacy $pharmacy, private Incidents $incidents) {}

    public function send(int $prescriptionId): object
    {
        return DB::transaction(function () use ($prescriptionId) {
            // Row lock: the retry command and the button cannot send the same one at once.
            $rx = DB::table('prescriptions')->where('id', $prescriptionId)->lockForUpdate()->first();
            abort_if($rx === null, 404, 'No such prescription.');
            if (! in_array($rx->status, ['queued', 'retrying'], true)) {
                return $rx;
            }

            $attempt = $rx->attempts + 1;
            $outcome = $this->pharmacy->submit($rx->message_id);
            $delivered = in_array($outcome, ['accepted', 'already_received'], true);
            $status = match (true) {
                $delivered => 'sent',
                $outcome === 'rejected' => 'rejected',
                $attempt >= config('demo.max_attempts') => 'needs_person',
                default => 'retrying',
            };

            DB::table('delivery_attempts')->insert(['prescription_id' => $rx->id, 'number' => $attempt, 'outcome' => $outcome]);
            DB::table('prescriptions')->where('id', $rx->id)->update([
                'attempts' => $attempt,
                'status' => $status,
                'next_attempt_at' => $status === 'retrying' ? now()->addMinutes(2 ** $attempt) : null,
                'last_error' => $delivered ? null : $outcome,
            ]);
            if ($delivered) {
                DB::table('cases')->where('id', $rx->case_id)->update(['status' => 'completed']);
            } else {
                $this->incidents->record($outcome, $rx->case_id);
            }
            DB::table('case_events')->insert(['case_id' => $rx->case_id, 'what' => "Attempt $attempt: $outcome"]);

            return DB::table('prescriptions')->find($rx->id);
        });
    }

    public function retryDue(): int
    {
        $due = DB::table('prescriptions')->where('status', 'retrying')->where('next_attempt_at', '<=', now())->pluck('id');
        $due->each(fn ($id) => $this->send($id));

        return $due->count();
    }
}
