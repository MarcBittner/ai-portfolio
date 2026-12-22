<?php

namespace App\Providers;

use App\Salesforce\HttpSalesforce;
use App\Salesforce\SalesforceClient;
use App\Salesforce\SimulatedSalesforce;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->app->bind(SalesforceClient::class, fn () => config('salesforce.instance_url')
            ? new HttpSalesforce(config('salesforce.instance_url'), (string) config('salesforce.access_token'), config('salesforce.api_version'))
            : new SimulatedSalesforce);
    }
}
