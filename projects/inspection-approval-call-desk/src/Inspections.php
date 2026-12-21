<?php
declare(strict_types=1);

namespace Mpi;

final class Inspections
{
    public static function all(): array
    {
        return [
            'ro-4821' => [
                'customer' => 'Dana R.', 'vehicle' => '2019 Honda CR-V', 'tz_offset' => -7, 'advisor' => 'Luis',
                'items' => [
                    ['id' => 'brakes', 'name' => 'front brake pads and rotors', 'severity' => 'red', 'price' => 489.0, 'why' => 'the pads are at 2 mm and the rotors are scored'],
                    ['id' => 'tires', 'name' => 'two rear tires', 'severity' => 'yellow', 'price' => 312.0, 'why' => 'tread is at 4/32 and wearing unevenly'],
                    ['id' => 'wipers', 'name' => 'wiper blades', 'severity' => 'green', 'price' => 38.0, 'why' => 'the rubber is cracked'],
                ],
            ],
            'ro-4822' => [
                'customer' => 'Marcus T.', 'vehicle' => '2016 Ford F-150', 'tz_offset' => -5, 'advisor' => 'Priya',
                'items' => [
                    ['id' => 'battery', 'name' => 'battery', 'severity' => 'red', 'price' => 214.0, 'why' => 'it fails the load test'],
                    ['id' => 'cabin-filter', 'name' => 'cabin air filter', 'severity' => 'green', 'price' => 46.0, 'why' => 'it is clogged'],
                ],
            ],
        ];
    }

    public static function get(string $id): array
    {
        return self::all()[$id] ?? throw new \InvalidArgumentException("unknown inspection $id");
    }

    public static function replyPresets(): array
    {
        return [
            'ro-4821' => [
                'Yes, do the brakes.',
                'How much is the tires one?',
                'Skip the tires.',
                'Yes to the wipers.',
                'I am driving, call me back after 5.',
                'STOP calling me.',
            ],
            'ro-4822' => ['Go ahead and replace it.', 'Why does the filter matter?', 'No thanks.'],
        ];
    }
}
