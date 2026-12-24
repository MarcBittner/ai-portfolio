<?php

use Illuminate\Http\Request;

// The built-in server asks here first; a file that exists is served as it is.
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH);
if (PHP_SAPI === 'cli-server' && is_string($path) && $path !== '/' && ! str_ends_with($path, '.php') && ! str_contains($path, '..') && is_file(__DIR__.$path)) {
    return false;
}

define('LARAVEL_START', microtime(true));
require __DIR__.'/../vendor/autoload.php';
$app = require __DIR__.'/../bootstrap/app.php';
$app->handleRequest(Request::capture());
