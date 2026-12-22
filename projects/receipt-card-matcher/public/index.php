<?php

declare(strict_types=1);

require __DIR__ . '/../vendor/autoload.php';

use Matcher\Api;
use Matcher\Model;
use Matcher\Store;

$path = (string) parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
$method = $_SERVER['REQUEST_METHOD'];
$send = function (int $status, array $data): void {
    http_response_code($status);
    header('Content-Type: application/json');
    header('Cache-Control: no-store');
    echo json_encode($data);
};

if ($path === '/health') {
    $send(200, ['status' => 'ok']);
    return;
}
if (str_starts_with($path, '/api/')) {
    $store = new Store(new PDO('sqlite:' . (getenv('DB_PATH') ?: '/tmp/receipts.db')));
    $body = json_decode((string) file_get_contents('php://input', false, null, 0, 65536), true);
    // Requiring JSON keeps other sites from posting forms at the API.
    if ($method === 'POST' && !str_starts_with($_SERVER['CONTENT_TYPE'] ?? '', 'application/json')) {
        $send(415, ['error' => 'Send JSON.']);
        return;
    }
    $send(...(new Api($store, new Model((string) getenv('LLM_GATEWAY_URL'))))->handle($method, $path, is_array($body) ? $body : []));
    return;
}

$dist = realpath(getenv('WEB_DIST') ?: __DIR__ . '/../web/dist');
$file = $dist ? realpath($dist . ($path === '/' ? '/index.html' : $path)) : false;
if ($file && str_starts_with($file, $dist . '/') && is_file($file)) {
    $type = ['html' => 'text/html; charset=utf-8', 'js' => 'text/javascript', 'css' => 'text/css'][pathinfo($file, PATHINFO_EXTENSION)] ?? 'application/octet-stream';
    header("Content-Type: {$type}");
    readfile($file);
    return;
}
http_response_code(404);
