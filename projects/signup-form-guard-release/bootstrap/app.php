<?php

use Illuminate\Database\QueryException;
use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;
use Illuminate\Validation\ValidationException;
use Symfony\Component\HttpKernel\Exception\HttpExceptionInterface;

return Application::configure(basePath: dirname(__DIR__))
    ->withRouting(using: function () {
        require __DIR__.'/../routes/web.php';
    })
    ->withCommands([__DIR__.'/../routes/console.php'])
    ->withMiddleware(fn (Middleware $middleware) => $middleware)
    ->withExceptions(function (Exceptions $exceptions) {
        $exceptions->render(fn (ValidationException $e) => response()->json(['reason' => $e->validator->errors()->first()], 422));
        $exceptions->render(fn (HttpExceptionInterface $e) => response()->json(['reason' => $e->getMessage() ?: 'There is nothing at this address.'], $e->getStatusCode()));
        $exceptions->render(fn (QueryException $e) => $e->getCode() === '57014'
            ? response()->json(['reason' => 'This list takes too long to replay. Try fewer signups.'], 422)
            : response()->json(['reason' => 'The database did not answer. Try again in a moment.'], 424));
    })->create();
