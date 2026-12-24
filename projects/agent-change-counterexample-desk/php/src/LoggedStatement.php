<?php

declare(strict_types=1);

namespace Desk;

use PDO;
use PDOStatement;

final class LoggedStatement extends PDOStatement
{
    /** @var array<string|int, mixed> */
    private array $bound = [];

    protected function __construct(private readonly SqlLog $log)
    {
    }

    public function bindValue(int|string $param, mixed $value, int $type = PDO::PARAM_STR): bool
    {
        $this->bound[$param] = $value;

        return parent::bindValue($param, $value, $type);
    }

    public function execute(?array $params = null): bool
    {
        $this->log->add($this->queryString, $params ?? $this->bound);

        return parent::execute($params);
    }
}
