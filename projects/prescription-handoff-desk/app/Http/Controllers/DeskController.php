<?php

namespace App\Http\Controllers;

use App\Services\Delivery;
use App\Services\Pharmacy;
use App\Services\Queue;
use App\Services\Seeder;
use App\Services\Updates;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;

class DeskController
{
    public function state(Queue $queue, Pharmacy $pharmacy)
    {
        return [
            'pharmacy_mode' => $pharmacy->mode(),
            'clinicians' => DB::select("SELECT id, name, array_to_string(licensed_states, ',') AS states FROM clinicians ORDER BY id"),
            'waiting' => $queue->waiting(),
            'waiting_total' => DB::table('cases')->where('status', 'waiting_review')->count(),
            'prescriptions' => DB::select('SELECT r.id, r.status, r.attempts, r.next_attempt_at, r.message_id, c.external_ref, c.medication,
                    i.times_received, e.type AS last_update, e.result AS last_update_result
                FROM prescriptions r JOIN cases c ON c.id = r.case_id
                LEFT JOIN pharmacy_inbox i ON i.message_id = r.message_id
                LEFT JOIN LATERAL (SELECT type, result FROM webhook_events w WHERE w.prescription_id = r.id ORDER BY at DESC LIMIT 1) e ON true
                ORDER BY r.id DESC LIMIT 25'),
            'incidents' => DB::table('incidents')->orderByDesc('last_seen')->get(),
        ];
    }

    public function approve(Request $request, Delivery $delivery, int $case)
    {
        $clinicianId = $request->validate(['clinician_id' => 'required|integer'])['clinician_id'];

        $rxId = DB::transaction(function () use ($case, $clinicianId) {
            $row = DB::table('cases')->where('id', $case)->lockForUpdate()->first();
            abort_if($row === null, 404, 'No such case.');
            abort_if($row->status !== 'waiting_review', 409, 'This case was already approved.');
            $clinician = DB::selectOne('SELECT name, ?::bpchar = ANY(licensed_states) AS licensed FROM clinicians WHERE id = ?', [$row->state, $clinicianId]);
            abort_if($clinician === null, 422, 'Unknown clinician.');
            abort_unless($clinician->licensed, 422, "{$clinician->name} is not licensed in {$row->state}. Pick a clinician who is.");

            DB::table('cases')->where('id', $case)->update(['status' => 'approved', 'clinician_id' => $clinicianId]);
            DB::table('case_events')->insert(['case_id' => $case, 'what' => "Approved by {$clinician->name}"]);

            return DB::table('prescriptions')->insertGetId(['case_id' => $case, 'message_id' => (string) Str::uuid(), 'status' => 'queued']);
        });

        // Sent after the approval commits, so a pharmacy failure never undoes it.
        return ['data' => $delivery->send($rxId)];
    }

    public function retry(Delivery $delivery, int $prescription)
    {
        return ['data' => $delivery->send($prescription)];
    }

    public function webhook(Request $request, Updates $updates)
    {
        return $updates->receive($request->getContent(), (string) $request->header('X-Pharmacy-Signature'));
    }

    public function simulateUpdate(Request $request, Updates $updates)
    {
        $data = $request->validate(['prescription_id' => 'required|integer', 'type' => 'required|in:filled,shipped']);
        $rx = DB::table('prescriptions')->find($data['prescription_id']);
        abort_if($rx === null, 404, 'No such prescription.');
        // One event id per prescription and type, so pressing twice is a true redelivery.
        $body = json_encode(['event_id' => "evt-{$rx->id}-{$data['type']}", 'message_id' => $rx->message_id, 'type' => $data['type']]);

        return $updates->receive($body, Updates::sign($body));
    }

    public function pharmacyMode(Request $request, Pharmacy $pharmacy)
    {
        $mode = $request->validate(['mode' => 'required|in:'.implode(',', Pharmacy::MODES)])['mode'];
        $pharmacy->setMode($mode);

        return ['mode' => $mode];
    }

    public function reset(Seeder $seeder)
    {
        $seeder->run(config('demo.history'));

        return ['reset' => true];
    }
}
