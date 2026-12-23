<?php

declare(strict_types=1);

use Review\Infrastructure\Kernel;
use Symfony\Component\HttpFoundation\Request;

// PHP's built-in server: let it serve the built web files itself.
if ('cli-server' === \PHP_SAPI) {
    $path = (string) parse_url($_SERVER['REQUEST_URI'] ?? '/', \PHP_URL_PATH);
    if (str_starts_with($path, '/assets/') && is_file(__DIR__.$path) && !str_contains($path, '..')) {
        return false;
    }
}

require dirname(__DIR__).'/vendor/autoload.php';

$kernel = new Kernel('prod', false);
$request = Request::createFromGlobals();
$response = $kernel->handle($request);
$response->send();
$kernel->terminate($request, $response);
