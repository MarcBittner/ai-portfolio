<?php

namespace LeadMatching;

/** The few database calls the store needs, so the same SQL runs under WordPress and in the tests. */
interface Db
{
    /** @return int rows changed */
    public function run(string $sql, array $params = []): int;

    public function all(string $sql, array $params = []): array;

    /** @return bool false when a unique column already holds the value */
    public function insert(string $table, array $row): bool;
}

final class PdoDb implements Db
{
    public function __construct(private \PDO $pdo)
    {
    }

    public function run(string $sql, array $params = []): int
    {
        $s = $this->pdo->prepare($sql);
        $s->execute($params);
        return $s->rowCount();
    }

    public function all(string $sql, array $params = []): array
    {
        $s = $this->pdo->prepare($sql);
        $s->execute($params);
        return $s->fetchAll(\PDO::FETCH_ASSOC);
    }

    public function insert(string $table, array $row): bool
    {
        $names = implode(', ', array_keys($row));
        $marks = implode(', ', array_fill(0, count($row), '?'));
        try {
            $this->run("INSERT INTO $table ($names) VALUES ($marks)", array_values($row));
        } catch (\PDOException $e) {
            return false;
        }
        return true;
    }
}

final class WpdbDb implements Db
{
    public function __construct(private \wpdb $wpdb)
    {
    }

    private function prepared(string $sql, array $params): string
    {
        if (!$params) {
            return $sql;
        }
        $parts = explode('?', $sql);
        $out = array_shift($parts);
        $values = [];
        foreach ($parts as $i => $part) {
            $value = $params[$i];
            if ($value === null) {
                $out .= 'NULL' . $part;
                continue;
            }
            $out .= (is_int($value) ? '%d' : '%s') . $part;
            $values[] = $value;
        }
        return $values ? $this->wpdb->prepare($out, $values) : $out;
    }

    public function run(string $sql, array $params = []): int
    {
        return (int) $this->wpdb->query($this->prepared($sql, $params));
    }

    public function all(string $sql, array $params = []): array
    {
        return $this->wpdb->get_results($this->prepared($sql, $params), ARRAY_A) ?: [];
    }

    public function insert(string $table, array $row): bool
    {
        $quiet = $this->wpdb->suppress_errors(true);
        $ok = $this->wpdb->insert($table, $row);
        $this->wpdb->suppress_errors($quiet);
        return $ok !== false;
    }
}
