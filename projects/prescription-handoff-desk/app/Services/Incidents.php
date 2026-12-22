<?php

namespace App\Services;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

class Incidents
{
    private const KINDS = [
        'timeout' => ['Pharmacy did not answer in time', 'The prescription may have arrived. Resend with the same message id; never create a new one.'],
        'unavailable' => ['Pharmacy API returned 503', 'Retries are scheduled. Check the pharmacy status page if the count keeps rising.'],
        'rejected' => ['Pharmacy rejected the prescription', 'Do not retry. A person checks prescriber and patient details with the pharmacy.'],
        'bad_signature' => ['Webhook signature did not match', 'Confirm the shared secret. The update was not applied.'],
    ];

    public function record(string $kind, int $caseId): void
    {
        [$title, $playbook] = self::KINDS[$kind];
        DB::insert(
            'INSERT INTO incidents (fingerprint, title, playbook, last_case_id) VALUES (?, ?, ?, ?)
             ON CONFLICT (fingerprint) DO UPDATE SET occurrences = incidents.occurrences + 1,
                 last_case_id = EXCLUDED.last_case_id, last_seen = now()',
            [$kind, $title, $playbook, $caseId],
        );
        Log::error($title, ['fingerprint' => $kind, 'case_id' => $caseId]);
    }
}
