<?php

declare(strict_types=1);

spl_autoload_register(static function (string $class): void {
    $file = __DIR__ . '/../src/' . str_replace(['StockPush\\', '\\'], ['', '/'], $class) . '.php';
    if (is_file($file)) {
        require $file;
    }
});

$path = (string) parse_url((string) $_SERVER['REQUEST_URI'], PHP_URL_PATH);
$static = ['/' => ['index.html', 'text/html'], '/app.js' => ['app.js', 'text/javascript'], '/style.css' => ['style.css', 'text/css'],
    '/icon.svg' => ['icon.svg', 'image/svg+xml']];
if (isset($static[$path]) && in_array($_SERVER['REQUEST_METHOD'], ['GET', 'HEAD'], true)) {
    header("Content-Type: {$static[$path][1]}; charset=utf-8");
    header('Cache-Control: no-cache');
    readfile(__DIR__ . '/' . $static[$path][0]);
    return;
}
try {
    [$status, $answer] = StockPush\Api::answer($_SERVER['REQUEST_METHOD'], $path, (string) file_get_contents('php://input'));
} catch (Throwable $e) {
    error_log((string) $e);
    [$status, $answer] = [500, ['detail' => 'Something went wrong here. Press Reset sample data and try again.']];
}
http_response_code($status);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: private, no-store');
echo json_encode($answer, JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);
