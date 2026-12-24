<?php

use App\Review\Unreadable;
use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;
use Illuminate\Http\Request;

return Application::configure(basePath: dirname(__DIR__))
    ->withRouting(api: __DIR__.'/../routes/api.php', apiPrefix: '')
    ->withMiddleware(function (Middleware $middleware): void {
        // Code must arrive as typed: no trimming, no empty strings turned into null.
        $middleware->use([]);
    })
    ->withExceptions(function (Exceptions $exceptions): void {
        $exceptions->shouldRenderJsonWhen(fn (Request $request) => true);
        $exceptions->dontReport([Unreadable::class, InvalidArgumentException::class]);
        $exceptions->render(fn (Unreadable|InvalidArgumentException $e) => response()->json(['message' => $e->getMessage()], 422));
    })->create();
