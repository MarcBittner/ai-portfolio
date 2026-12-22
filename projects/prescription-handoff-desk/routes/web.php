<?php

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Route;

Route::view('/', 'desk');
Route::get('health', function () {
    DB::select('SELECT 1');

    return ['status' => 'ok'];
});
