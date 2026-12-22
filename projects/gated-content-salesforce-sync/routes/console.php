<?php

use App\Leads\LeadSync;
use Illuminate\Support\Facades\Artisan;

Artisan::command('leads:sync', function (LeadSync $sync) {
    $this->info($sync->syncPending().' leads processed');
})->purpose('Send pending leads to Salesforce');
