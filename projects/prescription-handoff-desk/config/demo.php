<?php

return [
    // Published on purpose: the data is invented and the page has to sign its own requests.
    'webhook_secret' => env('PHARMACY_WEBHOOK_SECRET', 'demo-pharmacy-secret'),
    'history' => (int) env('DEMO_HISTORY_CASES', 50000),
    'max_attempts' => 5,
];
