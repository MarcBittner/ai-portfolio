<?php
declare(strict_types=1);

namespace Club;

final class Scenarios
{
    /** @return array<string, array<string, mixed>> */
    public static function all(): array
    {
        return [
            'tee-time-release' => [
                'title' => 'Tee-time release at 7:00 am: members book the same slots at once',
                'story' => 'Courses open the sheet 7 days out at a fixed time. Today one region, one MySQL primary, no cache. Peak is the first 90 seconds.',
                'baseline' => ['peak_rps' => 120, 'queries_per_request' => 9, 'cache_hit' => 0.0, 'storage_gb' => 400, 'transfer_gb' => 1800, 'multi_az' => true],
                'proposed' => ['peak_rps' => 600, 'queries_per_request' => 9, 'cache_hit' => 0.0, 'storage_gb' => 400, 'transfer_gb' => 3600, 'multi_az' => true],
            ],
            'member-app-notify' => [
                'title' => 'Member app: push and email reminders for every booking',
                'story' => 'A new notification path reads upcoming bookings per member and writes a delivery log row per message.',
                'baseline' => ['peak_rps' => 150, 'queries_per_request' => 7, 'cache_hit' => 0.0, 'storage_gb' => 500, 'transfer_gb' => 2200, 'multi_az' => true],
                'proposed' => ['peak_rps' => 260, 'queries_per_request' => 11, 'cache_hit' => 0.0, 'storage_gb' => 900, 'transfer_gb' => 3000, 'multi_az' => true],
            ],
            'second-region' => [
                'title' => 'Second region for a new market, active-passive',
                'story' => 'A standby stack in a second region with a cross-region MySQL read replica and the same task fleet at minimum size.',
                'baseline' => ['peak_rps' => 200, 'queries_per_request' => 8, 'cache_hit' => 0.0, 'storage_gb' => 600, 'transfer_gb' => 2500, 'multi_az' => true],
                'proposed' => ['peak_rps' => 200, 'queries_per_request' => 8, 'cache_hit' => 0.0, 'storage_gb' => 1200, 'transfer_gb' => 4200, 'multi_az' => true, 'standby_region' => true],
            ],
        ];
    }
}
