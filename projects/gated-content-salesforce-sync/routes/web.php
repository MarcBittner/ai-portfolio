<?php

use App\Http\Controllers\ContentController;
use App\Http\Controllers\DeskController;
use App\Http\Controllers\SessionController;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Route;

Route::get('/health', function () {
    DB::select('SELECT 1');

    return ['status' => 'ok'];
});

// block(): requests of one session run one after another, so none can write back a session that sign-out ended.
Route::prefix('api')->group(function () {
    Route::get('session', [SessionController::class, 'show'])->block();
    Route::post('register', [SessionController::class, 'register'])->middleware('throttle:10,1')->block();
    Route::post('login', [SessionController::class, 'login'])->middleware('throttle:10,1')->block();
    Route::post('login/demo-staff', [SessionController::class, 'demoStaff'])->block();
    Route::post('logout', [SessionController::class, 'logout'])->block();
    Route::get('desk', [DeskController::class, 'index'])->block();
    Route::get('articles', [ContentController::class, 'index'])->block();
    Route::post('articles/{article}/download', [ContentController::class, 'download'])->middleware('auth')->block();

    Route::middleware('staff')->group(function () {
        Route::post('leads/{lead}/fix', [DeskController::class, 'fix'])->block();
        Route::post('reset', [DeskController::class, 'reset'])->block();
        Route::put('articles/{article}', [ContentController::class, 'update'])->block();
    });
});

Route::get('/{any?}', fn () => response()->file(public_path('app/index.html')))->where('any', '^(?!api/).*$');
