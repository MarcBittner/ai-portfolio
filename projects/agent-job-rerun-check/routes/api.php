<?php

use App\Bench\Samples;
use App\Review\Facts;
use App\Review\Review;
use App\Review\Rewriter;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Route;

$code = function (Request $r): string {
    $code = $r->json('code');
    if (! is_string($code) || trim($code) === '') {
        throw new InvalidArgumentException('Paste a job class first.');
    }
    if (strlen($code) > 60_000) {
        throw new InvalidArgumentException('That is more than 60 KB of code. Paste one job at a time.');
    }

    return $code;
};
$facts = fn (Request $r): Facts => Facts::from(is_array($r->json('facts')) ? $r->json('facts') : []);

Route::get('/health', fn () => ['status' => 'ok']);

Route::get('/', fn () => is_file(public_path('app/index.html'))
    ? response()->file(public_path('app/index.html'), ['Content-Type' => 'text/html; charset=utf-8', 'Cache-Control' => 'no-cache'])
    : response('The page is not built. Run npm run build in web.', 404));

Route::get('/api/samples', fn () => ['samples' => Samples::all(), 'facts' => Facts::defaults(), 'model' => (bool) config('services.llm.url')]);

Route::post('/api/review', fn (Request $r) => Review::of($code($r), $facts($r)));

Route::post('/api/measure', function (Request $r) use ($code, $facts) {
    $sample = Samples::matching($code($r));
    if (! $sample) {
        throw new InvalidArgumentException('Only the unchanged samples are run for real. Pasted code is read, never run.');
    }

    return ['jobs' => Samples::measure($sample['id'], $facts($r))];
});

Route::post('/api/rewrite', fn (Request $r) => Rewriter::rewrite($code($r), $facts($r)));
