<?php

namespace Gate;

use PDO;

/** Destroys a throwaway orders database and rebuilds it from the backup and the order journal. */
final class Drill
{
    private const BEFORE_BACKUP = 300;
    private const AFTER_BACKUP = 40;

    public static function run(bool $journaling): array
    {
        $dir = sys_get_temp_dir() . '/drill-' . bin2hex(random_bytes(6));
        mkdir($dir);
        try {
            $db = self::open("$dir/primary.sqlite");
            $db->exec('CREATE TABLE orders (id TEXT PRIMARY KEY, drug TEXT)');
            self::write($db, 0, self::BEFORE_BACKUP, null);
            $db->exec('VACUUM INTO ' . $db->quote("$dir/backup.sqlite"));
            self::write($db, self::BEFORE_BACKUP, self::AFTER_BACKUP, $journaling ? "$dir/journal.ndjson" : null);
            $expected = self::fingerprint($db);
            unset($db);

            unlink("$dir/primary.sqlite");
            $start = hrtime(true);
            copy("$dir/backup.sqlite", "$dir/primary.sqlite");
            $db = self::open("$dir/primary.sqlite");
            $restored = (int) $db->query('SELECT COUNT(*) FROM orders')->fetchColumn();
            $replayed = 0;
            if (is_file("$dir/journal.ndjson")) {
                $insert = $db->prepare('INSERT OR IGNORE INTO orders VALUES (?, ?)');
                $db->beginTransaction();
                foreach (file("$dir/journal.ndjson") as $line) {
                    $o = json_decode($line, true);
                    $insert->execute([$o['id'], $o['drug']]);
                    $replayed += $insert->rowCount();
                }
                $db->commit();
            }
            $ms = (hrtime(true) - $start) / 1e6;
            $total = self::BEFORE_BACKUP + self::AFTER_BACKUP;
            $lost = $total - (int) $db->query('SELECT COUNT(*) FROM orders')->fetchColumn();
            return ['journaling' => $journaling, 'taken' => $total, 'from_backup' => $restored,
                'from_journal' => $replayed, 'lost' => $lost, 'restore_ms' => round($ms, 1),
                'identical' => self::fingerprint($db) === $expected, 'passed' => $lost === 0];
        } finally {
            array_map('unlink', glob("$dir/*"));
            rmdir($dir);
        }
    }

    private static function open(string $path): PDO
    {
        return new PDO("sqlite:$path", options: [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
    }

    private static function write(PDO $db, int $from, int $count, ?string $journal): void
    {
        $insert = $db->prepare('INSERT INTO orders VALUES (?, ?)');
        $db->beginTransaction();
        for ($i = $from; $i < $from + $count; $i++) {
            $order = ['id' => "MO-$i", 'drug' => ['morphine', 'lorazepam', 'ondansetron'][$i % 3]];
            $insert->execute([$order['id'], $order['drug']]);
            if ($journal) {
                file_put_contents($journal, json_encode($order) . "\n", FILE_APPEND);
            }
        }
        $db->commit();
    }

    private static function fingerprint(PDO $db): string
    {
        return hash('sha256', json_encode($db->query('SELECT * FROM orders ORDER BY id')->fetchAll(PDO::FETCH_NUM)));
    }
}
