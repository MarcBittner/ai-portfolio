<?php

$root = dirname(__DIR__);
require "$root/vendor/autoload.php";

$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
if ($path === '/') {
    header('content-type: text/html; charset=utf-8');
    readfile(__DIR__ . '/index.html');
    return;
}
$app = new Gate\App($root, sys_get_temp_dir() . '/release-gate-state.json');
$input = json_decode(file_get_contents('php://input'), true);
[$status, $body] = $app->handle($_SERVER['REQUEST_METHOD'], $path, is_array($input) ? $input : []);
http_response_code($status);
header('content-type: ' . (is_string($body) ? 'text/plain' : 'application/json'));
echo is_string($body) ? $body : json_encode($body);
