<?php

declare(strict_types=1);

namespace Desk;

use PDO;
use PDOStatement;

final class LoggedPdo extends PDO
{
    public function __construct(private readonly SqlLog $log)
    {
        parent::__construct('sqlite::memory:', null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_STATEMENT_CLASS => [LoggedStatement::class, [$log]],
        ]);
    }

    public function query(string $query, ?int $fetchMode = null, mixed ...$fetchModeArgs): PDOStatement|false
    {
        $this->log->add($query, []);

        return parent::query($query, $fetchMode, ...$fetchModeArgs);
    }

    public function exec(string $statement): int|false
    {
        $this->log->add($statement, []);

        return parent::exec($statement);
    }
}
