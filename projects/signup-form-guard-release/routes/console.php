<?php

use App\Sample;
use Illuminate\Support\Facades\Artisan;

Artisan::command('sample:store', fn () => Sample::store())->purpose('Store the invented signups');
