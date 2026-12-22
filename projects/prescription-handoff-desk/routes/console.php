<?php

use App\Services\Delivery;
use App\Services\Seeder;
use Illuminate\Support\Facades\Artisan;

Artisan::command('deliveries:retry', function (Delivery $delivery) {
    $this->info($delivery->retryDue().' retried');
})->purpose('Resend prescriptions whose backoff has passed');

Artisan::command('demo:seed', function (Seeder $seeder) {
    $seeder->run(config('demo.history'));
})->purpose('Rebuild the invented sample data');
