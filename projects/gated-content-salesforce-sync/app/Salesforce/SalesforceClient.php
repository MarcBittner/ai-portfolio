<?php

namespace App\Salesforce;

interface SalesforceClient
{
    /** Creates or updates the Lead whose external id is $key and returns its Salesforce id. */
    public function upsertLead(string $key, array $fields): string;
}
