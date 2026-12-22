<?php

namespace App\Salesforce;

use Illuminate\Support\Facades\DB;

/** Stands in for a Salesforce org: the validation rules of its Lead object and an upsert by external id. */
class SimulatedSalesforce implements SalesforceClient
{
    public const STATES = ['AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'DC', 'FL', 'GA', 'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD', 'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ', 'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY'];

    public const JOB_FUNCTIONS = ['IT', 'Public Safety', 'Finance', 'Procurement', 'Elected Official', 'Education'];

    public function upsertLead(string $key, array $fields): string
    {
        foreach (['LastName', 'Company'] as $required) {
            if (trim((string) ($fields[$required] ?? '')) === '') {
                throw new SalesforceError('REQUIRED_FIELD_MISSING', "Required fields are missing: [$required]", [$required]);
            }
        }
        foreach (['State__c' => self::STATES, 'Job_Function__c' => self::JOB_FUNCTIONS] as $field => $allowed) {
            if (! in_array($fields[$field] ?? '', $allowed, true)) {
                throw new SalesforceError('INVALID_OR_NULL_FOR_RESTRICTED_PICKLIST', "bad value for restricted picklist field: {$fields[$field]}", [$field]);
            }
        }

        $id = DB::table('salesforce_leads')->where('external_key', $key)->value('salesforce_id')
            ?? '00Q'.strtoupper(substr(hash('sha256', $key), 0, 15));
        DB::table('salesforce_leads')->updateOrInsert(['external_key' => $key], ['salesforce_id' => $id, 'payload' => json_encode($fields)]);

        return $id;
    }
}
