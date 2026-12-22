<?php

namespace App\Salesforce;

use Illuminate\Http\Client\ConnectionException;
use Illuminate\Support\Facades\Http;

class HttpSalesforce implements SalesforceClient
{
    public function __construct(private string $instanceUrl, private string $token, private string $version) {}

    public function upsertLead(string $key, array $fields): string
    {
        $url = rtrim($this->instanceUrl, '/')."/services/data/{$this->version}/sobjects/Lead/Campaign_Key__c/".rawurlencode($key);

        try {
            $response = Http::withToken($this->token)->acceptJson()->timeout(10)->patch($url, $fields);
        } catch (ConnectionException $e) {
            throw new SalesforceError('SERVER_UNAVAILABLE', $e->getMessage());
        }

        if ($response->successful()) {
            return (string) $response->json('id', '');
        }
        if ($response->serverError()) {
            throw new SalesforceError('SERVER_UNAVAILABLE', "Salesforce answered {$response->status()}");
        }
        $error = $response->json('0', []);

        throw new SalesforceError($error['errorCode'] ?? 'UNKNOWN_EXCEPTION', $error['message'] ?? "Salesforce answered {$response->status()}", $error['fields'] ?? []);
    }
}
