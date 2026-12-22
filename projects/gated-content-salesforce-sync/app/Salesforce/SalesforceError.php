<?php

namespace App\Salesforce;

use RuntimeException;

class SalesforceError extends RuntimeException
{
    private const TRANSIENT = ['UNABLE_TO_LOCK_ROW', 'REQUEST_LIMIT_EXCEEDED', 'SERVER_UNAVAILABLE'];

    public function __construct(public readonly string $errorCode, string $message, public readonly array $fields = [])
    {
        parent::__construct($message);
    }

    public function isTransient(): bool
    {
        return in_array($this->errorCode, self::TRANSIENT, true);
    }
}
