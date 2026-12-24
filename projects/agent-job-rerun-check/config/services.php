<?php

return [
    'supplier' => ['url' => 'https://supplier.example'],
    'payments' => ['url' => 'https://payments.example'],
    'llm' => [
        'url' => env('LLM_GATEWAY_URL'),
        'key' => env('LLM_GATEWAY_KEY'),
        'model' => env('LLM_MODEL', 'default'),
    ],
];
