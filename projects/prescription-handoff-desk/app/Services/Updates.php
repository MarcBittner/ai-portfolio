<?php

namespace App\Services;

use Illuminate\Support\Facades\DB;

/** Applies pharmacy status updates, which arrive repeated and out of order. */
class Updates
{
    private const RANK = ['queued' => 0, 'retrying' => 0, 'sent' => 1, 'filled' => 2, 'shipped' => 3];

    public function __construct(private Incidents $incidents) {}

    public function receive(string $body, string $signature): array
    {
        $data = json_decode($body, true);
        abort_unless(
            is_array($data) && is_string($data['event_id'] ?? null) && is_string($data['message_id'] ?? null)
                && preg_match('/^[0-9a-f-]{36}$/', $data['message_id']) && in_array($data['type'] ?? null, ['filled', 'shipped'], true),
            422, 'Expected event_id, message_id and type (filled or shipped).',
        );
        $rx = DB::table('prescriptions')->where('message_id', $data['message_id'])->first();
        abort_if($rx === null, 404, 'Unknown message_id.');

        if (! hash_equals(self::sign($body), $signature)) {
            $this->incidents->record('bad_signature', $rx->case_id);
            abort(401, 'Bad signature.');
        }

        return DB::transaction(function () use ($data, $rx) {
            $rx = DB::table('prescriptions')->where('id', $rx->id)->lockForUpdate()->first();
            $new = DB::table('webhook_events')->insertOrIgnore([
                'event_id' => $data['event_id'], 'prescription_id' => $rx->id, 'type' => $data['type'], 'result' => 'received',
            ]);
            if (! $new) {
                return ['result' => 'duplicate_ignored', 'status' => $rx->status];
            }
            // A closed prescription stays closed; otherwise the status only moves forward.
            $forward = isset(self::RANK[$rx->status]) && self::RANK[$data['type']] > self::RANK[$rx->status];
            $result = $forward ? 'applied' : 'stale_ignored';
            if ($forward) {
                DB::table('prescriptions')->where('id', $rx->id)->update(['status' => $data['type'], 'next_attempt_at' => null, 'last_error' => null]);
                DB::table('cases')->where('id', $rx->case_id)->update(['status' => 'completed']);
            }
            DB::table('webhook_events')->where('event_id', $data['event_id'])->update(['result' => $result]);
            DB::table('case_events')->insert(['case_id' => $rx->case_id, 'what' => "Pharmacy update {$data['type']}: $result"]);

            return ['result' => $result, 'status' => $forward ? $data['type'] : $rx->status];
        });
    }

    public static function sign(string $body): string
    {
        return hash_hmac('sha256', $body, config('demo.webhook_secret'));
    }
}
