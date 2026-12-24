<?php

declare(strict_types=1);

// The browser gets two folders and no Composer autoloader: that one also loads the test tools.
spl_autoload_register(static function (string $class): void {
    foreach (['Desk\\' => __DIR__ . '/', 'GraphQL\\' => __DIR__ . '/../vendor/webonyx/graphql-php/src/'] as $prefix => $dir) {
        $file = $dir . str_replace('\\', '/', substr($class, strlen($prefix))) . '.php';
        if (str_starts_with($class, $prefix) && is_file($file)) {
            require $file;
        }
    }
});

$dir = $argv[1] ?? '/work';
ob_start();
Desk\Job::run(
    json_decode((string) file_get_contents("$dir/job.json"), true, 512, JSON_THROW_ON_ERROR),
    "$dir/OrderHistory.php",
    "$dir/OrderHistoryTest.php",
    "$dir/result.json",
);
