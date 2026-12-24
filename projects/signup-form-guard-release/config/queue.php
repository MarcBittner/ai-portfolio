<?php

return [
    'default' => env('QUEUE_CONNECTION', 'database'),
    'connections' => [
        'sync' => ['driver' => 'sync'],
        // A job whose worker died is given to the next worker after this many seconds.
        'database' => ['driver' => 'database', 'table' => 'jobs', 'queue' => 'default', 'retry_after' => 4, 'after_commit' => true],
    ],
    'failed' => ['driver' => 'null'],
];
