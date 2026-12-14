<?php
declare(strict_types=1);

namespace Club;

final class Schema
{
    /** @return array<string, array{rows: int, indexes: array<string, list<string>>}> */
    public static function tables(): array
    {
        return [
            'tee_times' => ['rows' => 18_000_000, 'indexes' => ['PRIMARY' => ['id'], 'idx_course' => ['course_id']]],
            'bookings' => ['rows' => 42_000_000, 'indexes' => ['PRIMARY' => ['id'], 'idx_member' => ['member_id']]],
            'members' => ['rows' => 2_400_000, 'indexes' => ['PRIMARY' => ['id'], 'uq_email' => ['email']]],
            'notification_log' => ['rows' => 120_000_000, 'indexes' => ['PRIMARY' => ['id']]],
        ];
    }

    /** @return array<string, array{title: string, sql: string}> */
    public static function samples(): array
    {
        return [
            'open-slots' => [
                'title' => 'Open slots for a course on a date (the 7:00 am hot path)',
                'sql' => "SELECT * FROM tee_times WHERE course_id = 42 AND tee_date = '2026-12-20' AND status = 'open' ORDER BY tee_time LIMIT 50",
            ],
            'member-upcoming' => [
                'title' => 'A member\'s upcoming bookings (member app home screen)',
                'sql' => "SELECT id, tee_time_id, party_size FROM bookings WHERE member_id = 981 AND DATE(created_at) >= '2026-12-14' ORDER BY created_at DESC",
            ],
            'member-search' => [
                'title' => 'Front-desk member search by name',
                'sql' => "SELECT * FROM members WHERE last_name LIKE '%son' ORDER BY last_name LIMIT 20 OFFSET 40000",
            ],
            'pending-notifications' => [
                'title' => 'Notification worker: next batch of undelivered reminders',
                'sql' => "SELECT id, member_id FROM notification_log WHERE delivered_at IS NULL AND channel = 'push' ORDER BY id LIMIT 500",
            ],
        ];
    }
}
