<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

class CaseController
{
    public function store(Request $request)
    {
        $partner = $request->attributes->get('partner');
        $key = (string) $request->header('Idempotency-Key');
        abort_if($key === '' || strlen($key) > 100, 422, 'Send an Idempotency-Key header (100 characters or fewer).');
        $data = $request->validate([
            'external_ref' => 'required|string|max:60',
            'patient_ref' => 'required|string|max:60',
            'state' => 'required|string|size:2|alpha:ascii|uppercase',
            'category' => 'required|string|max:60',
            'medication' => 'required|string|max:120',
        ]);
        ksort($data);
        $hash = hash('sha256', json_encode($data));

        return DB::transaction(function () use ($partner, $key, $data, $hash) {
            // Serialises concurrent retries of one key so the loser reads the winner's case.
            DB::select('SELECT pg_advisory_xact_lock(?, hashtext(?))', [$partner->id, $key]);
            $seen = DB::table('idempotency_keys')->where(['partner_id' => $partner->id, 'key' => $key])->first();
            if ($seen) {
                abort_if($seen->request_hash !== $hash, 409, 'This Idempotency-Key was already used with a different body.');

                return response()->json(['data' => $this->find($partner->id, $seen->case_id), 'replayed' => true], 200);
            }
            $id = DB::table('cases')->insertOrIgnore($data + ['partner_id' => $partner->id, 'status' => 'waiting_review']);
            abort_unless($id, 409, 'external_ref already exists for this partner.');
            $id = DB::table('cases')->where(['partner_id' => $partner->id, 'external_ref' => $data['external_ref']])->value('id');
            DB::table('idempotency_keys')->insert(['partner_id' => $partner->id, 'key' => $key, 'request_hash' => $hash, 'case_id' => $id]);
            DB::table('case_events')->insert(['case_id' => $id, 'what' => 'Received from partner']);

            return response()->json(['data' => $this->find($partner->id, $id), 'replayed' => false], 201);
        });
    }

    public function index(Request $request)
    {
        $partner = $request->attributes->get('partner');
        $page = $request->validate(['limit' => 'integer|min:1|max:100', 'after' => 'integer|min:0']);
        $limit = (int) ($page['limit'] ?? 25);
        $rows = DB::table('cases')->where('partner_id', $partner->id)->where('id', '>', (int) ($page['after'] ?? 0))
            ->orderBy('id')->limit($limit)->get();

        return ['data' => $rows, 'next_after' => $rows->count() === $limit ? $rows->last()->id : null];
    }

    public function show(Request $request, int $case)
    {
        $found = $this->find($request->attributes->get('partner')->id, $case);
        abort_if($found === null, 404, 'No such case.');

        return [
            'data' => $found,
            'prescription' => DB::table('prescriptions')->where('case_id', $case)->first(),
            'history' => DB::table('case_events')->where('case_id', $case)->orderBy('id')->get(['what', 'at']),
        ];
    }

    private function find(int $partnerId, int $id): ?object
    {
        return DB::table('cases')->where(['partner_id' => $partnerId, 'id' => $id])->first();
    }
}
