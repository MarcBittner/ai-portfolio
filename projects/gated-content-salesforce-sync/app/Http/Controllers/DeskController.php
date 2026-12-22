<?php

namespace App\Http\Controllers;

use App\Leads\Delivery;
use App\Leads\LeadSync;
use App\Models\Lead;
use App\Salesforce\SimulatedSalesforce;
use Carbon\CarbonImmutable;
use Database\Seeders\DatabaseSeeder;
use Illuminate\Http\Request;
use Illuminate\Validation\Rule;

class DeskController
{
    public function index(Delivery $delivery, DatabaseSeeder $seeder)
    {
        if (config('demo.sample_data')) {
            $seeder->refreshIfStale();
        }

        return [
            'sponsorships' => $delivery->report(CarbonImmutable::today()),
            'tickets' => Lead::query()
                ->join('sponsorships', 'sponsorships.id', '=', 'leads.sponsorship_id')
                ->where('leads.status', Lead::FAILED)
                ->orderBy('leads.id')
                ->get(['leads.*', 'sponsorships.sponsor']),
            'synced' => Lead::where('status', Lead::SYNCED)->orderByDesc('updated_at')->orderByDesc('id')->limit(6)->get(),
        ];
    }

    public function fix(Request $request, Lead $lead, LeadSync $sync)
    {
        abort_unless($lead->status === Lead::FAILED, 409, 'This ticket is already closed.');

        $lead->fill($request->validate([
            'last_name' => 'present|nullable|string|max:80',
            'organisation' => 'present|nullable|string|max:120',
            'state' => ['required', Rule::in(SimulatedSalesforce::STATES)],
            'job_function' => ['required', Rule::in(SimulatedSalesforce::JOB_FUNCTIONS)],
        ]));
        foreach (['last_name', 'organisation'] as $field) {
            $lead->{$field} ??= '';
        }

        return $sync->sync($lead);
    }

    public function reset(DatabaseSeeder $seeder)
    {
        $seeder->run();

        return ['reset' => true];
    }
}
