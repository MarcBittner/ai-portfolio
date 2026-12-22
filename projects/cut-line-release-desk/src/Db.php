<?php

declare(strict_types=1);

namespace Desk;

use PDO;

final class Db
{
    public static function connect(string $url): PDO
    {
        $u = parse_url($url);
        if ($u === false) {
            throw new \InvalidArgumentException('DATABASE_URL is not a URL');
        }
        parse_str($u['query'] ?? '', $query);
        $dsn = sprintf('pgsql:host=%s;port=%d;dbname=%s', $query['host'] ?? $u['host'] ?? '127.0.0.1', $u['port'] ?? 5432, ltrim($u['path'] ?? '/postgres', '/'));
        $pdo = new PDO($dsn, $u['user'] ?? 'app', $u['pass'] ?? '', [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ]);

        return $pdo;
    }
}
