<?php

namespace App\Leads;

use App\Models\Lead;
use App\Salesforce\SalesforceClient;
use App\Salesforce\SalesforceError;

class LeadSync
{
    public const MAX_ATTEMPTS = 3;

    public function __construct(private SalesforceClient $salesforce) {}

    public function sync(Lead $lead): Lead
    {
        if ($lead->status === Lead::NOT_QUALIFIED) {
            return $lead;
        }
        for ($try = 1; $try <= self::MAX_ATTEMPTS; $try++) {
            $lead->attempts++;
            try {
                $lead->fill([
                    'salesforce_id' => $this->salesforce->upsertLead($lead->campaign_key, $this->fields($lead)),
                    'status' => Lead::SYNCED,
                    'error_code' => null, 'error_message' => null, 'error_field' => null,
                ]);
                break;
            } catch (SalesforceError $e) {
                $lead->fill([
                    'status' => Lead::FAILED,
                    'error_code' => $e->errorCode,
                    'error_message' => mb_substr($e->getMessage(), 0, 255),
                    'error_field' => $e->fields[0] ?? null,
                ]);
                if (! $e->isTransient()) {
                    break;
                }
            }
        }
        $lead->save();

        return $lead;
    }

    public function syncPending(): int
    {
        return Lead::where('status', Lead::PENDING)->get()->each(fn (Lead $l) => $this->sync($l))->count();
    }

    public function fields(Lead $lead): array
    {
        return [
            'FirstName' => $lead->first_name,
            'LastName' => $lead->last_name,
            'Email' => $lead->email,
            'Company' => $lead->organisation,
            'State__c' => $lead->state,
            'Job_Function__c' => $lead->job_function,
            'LeadSource' => 'Sponsored content',
        ];
    }
}
