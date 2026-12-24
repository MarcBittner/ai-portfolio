<?php

use App\Desk;
use Illuminate\Support\Facades\Route;

Route::get('/health', [Desk::class, 'health']);
Route::post('/api/replay', [Desk::class, 'replay']);
Route::post('/api/form', [Desk::class, 'form']);
Route::post('/api/runs', [Desk::class, 'start']);
Route::get('/api/runs/{run}', [Desk::class, 'run'])->whereUuid('run');
Route::post('/api/runs/{run}/release', [Desk::class, 'release'])->whereUuid('run');
Route::delete('/api/runs/{run}', [Desk::class, 'forget'])->whereUuid('run');
Route::get('/', [Desk::class, 'page']);
