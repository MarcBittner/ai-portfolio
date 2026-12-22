<?php

use App\Http\Controllers\CaseController;
use App\Http\Controllers\DeskController;
use App\Services\Queue;
use Illuminate\Support\Facades\Route;

Route::prefix('v1')->group(function () {
    Route::middleware('partner')->group(function () {
        Route::post('cases', [CaseController::class, 'store']);
        Route::get('cases', [CaseController::class, 'index']);
        Route::get('cases/{case}', [CaseController::class, 'show'])->whereNumber('case');
    });
    // The clinician side has no sign-in; the README says so.
    Route::get('desk', [DeskController::class, 'state']);
    Route::get('query-plan', fn (Queue $queue) => $queue->plan());
    Route::post('cases/{case}/approve', [DeskController::class, 'approve'])->whereNumber('case');
    Route::post('prescriptions/{prescription}/retry', [DeskController::class, 'retry'])->whereNumber('prescription');
    Route::post('webhooks/pharmacy', [DeskController::class, 'webhook']);
    Route::post('demo/pharmacy-mode', [DeskController::class, 'pharmacyMode']);
    Route::post('demo/pharmacy-update', [DeskController::class, 'simulateUpdate']);
    Route::post('demo/reset', [DeskController::class, 'reset']);
});
