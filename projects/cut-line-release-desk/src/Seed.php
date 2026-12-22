<?php

declare(strict_types=1);

namespace Desk;

use PDO;

final class Seed
{
    private const ITEMS = [
        ['SSL: renew customer certificates 30 days ahead, with retry', 'SSL', 12, '', ''],
        ['Email: close incident actions on mail queue alerting', 'Email', 6, '', ''],
        ['WAF: let customers\' uptime monitors through', 'CDN / WAF', 8, '', ''],
        ['Email: rotate DKIM signing keys without bounced mail', 'Email', 10, '', 'DNS team'],
        ['CDN: purge cache by tag', 'CDN / WAF', 14, '', ''],
        ['EADN: roll out edge config without a restart', 'EADN', 12, 'Reload behaviour under load is not measured', ''],
        ['Backups: customer runs a restore drill themselves', 'Data protection', 15, 'Restore time for the largest sites', 'Storage team'],
        ['WAF: move the event store to a newer MariaDB', 'CDN / WAF', 13, '', ''],
    ];

    public static function run(PDO $db): void
    {
        $db->exec((string) file_get_contents(__DIR__ . '/schema.sql'));
        $item = $db->prepare('INSERT INTO items (position, title, area, days, unknown, needs_team) VALUES (?, ?, ?, ?, ?, ?)');
        foreach (self::ITEMS as $i => $row) {
            $item->execute([$i + 1, ...$row]);
        }
        $db->exec('INSERT INTO cycle VALUES (5, 20, 10, 14, 6, 8)');
        $db->exec("INSERT INTO release_state VALUES ('proposed', NULL, '', '')");
        $months = $db->prepare('INSERT INTO months VALUES (?, ?, ?, ?)');
        foreach ([['July', 9, 5], ['August', 8, 5], ['September', 8, 6], ['October', 7, 6], ['November', 7, 6]] as $i => $m) {
            $months->execute([$i, ...$m]);
        }
        $deploy = $db->prepare('INSERT INTO deploys (ai_assisted, build_h, wait_review_h, review_h, wait_release_h, failed, restore_min) VALUES (?, ?, ?, ?, ?, ?, ?)');
        // Deterministic sample: 39 changes over 90 days.
        for ($i = 0; $i < 39; $i++) {
            $ai = $i % 3 !== 0;
            $failed = in_array($i, [1, 5, 12, 17, 25], true);
            $deploy->execute([
                $ai ? 'true' : 'false',
                ($ai ? 5 : 16) + $i % 5,
                ($ai ? 30 : 14) + ($i * 7) % 23,
                ($ai ? 7 : 4) + $i % 4,
                10 + ($i * 5) % 17,
                $failed ? 'true' : 'false',
                $failed ? 40 + ($i * 13) % 90 : null,
            ]);
        }
    }
}
