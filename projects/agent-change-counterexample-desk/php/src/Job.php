<?php

declare(strict_types=1);

namespace Desk;

use ParseError;
use Throwable;

/** One job from the browser: run the change on many cases, or run its own tests. */
final class Job
{
    /** @param array{mode: string, cases?: list<array<string, mixed>>} $job */
    public static function run(array $job, string $changeFile, string $testFile, string $resultFile): void
    {
        $write = static function (array $result) use ($resultFile): void {
            file_put_contents($resultFile, json_encode($result, JSON_THROW_ON_ERROR | JSON_PARTIAL_OUTPUT_ON_ERROR | JSON_INVALID_UTF8_SUBSTITUTE));
        };
        $done = false;
        // A change can end the process: exit(), too much memory. The reader still needs a reason.
        register_shutdown_function(static function () use (&$done, $write): void {
            if (!$done) {
                $error = error_get_last();
                $write(['stopped' => [
                    'message' => $error === null ? 'The change ended the PHP process.' : $error['message'],
                    'file' => $error === null ? null : basename($error['file']),
                    'line' => $error['line'] ?? null,
                ]]);
            }
        });

        try {
            require $changeFile;
            if (!class_exists(\OrderHistory::class, false)) {
                throw new \RuntimeException('The file must declare the class OrderHistory.');
            }
            if ($job['mode'] === 'tests') {
                TestKit::$changeFile = $changeFile;
                require_once __DIR__ . '/helpers.php';
                require $testFile;
                $result = ['tests' => TestKit::$results, 'tried' => TestKit::$tried];
            } else {
                $result = ['traces' => array_map(static fn (array $case) => Walk::run($case, $changeFile), $job['cases'] ?? [])];
            }
        } catch (Throwable $e) {
            $result = ['stopped' => [
                'message' => ($e instanceof ParseError ? 'PHP cannot read the file: ' : '') . $e->getMessage(),
                'file' => basename($e->getFile()),
                'line' => $e->getLine(),
            ]];
        }
        $done = true;
        $write($result);
    }
}
