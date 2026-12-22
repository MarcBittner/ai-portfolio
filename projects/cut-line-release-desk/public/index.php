<?php

declare(strict_types=1);

require __DIR__ . '/../vendor/autoload.php';

use Desk\App;
use Desk\Db;
use Symfony\Component\HttpFoundation\Request;

$request = Request::createFromGlobals();
$path = $request->getPathInfo();

if ($path !== '/health' && !str_starts_with($path, '/api/')) {
    $dist = realpath(getenv('WEB_DIST') ?: __DIR__ . '/../web/dist');
    $file = $dist ? realpath($dist . ($path === '/' ? '/index.html' : $path)) : false;
    if ($file && str_starts_with($file, $dist . '/') && is_file($file)) {
        $type = ['html' => 'text/html; charset=utf-8', 'js' => 'text/javascript', 'css' => 'text/css'][pathinfo($file, PATHINFO_EXTENSION)] ?? 'application/octet-stream';
        header("Content-Type: {$type}");
        readfile($file);

        return;
    }
    http_response_code(404);

    return;
}

(new App(Db::connect((string) getenv('DATABASE_URL'))))->handle($request)->send();
