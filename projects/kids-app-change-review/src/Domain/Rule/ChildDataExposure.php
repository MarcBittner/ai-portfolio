<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

use Review\Domain\Change;
use Review\Domain\Finding;
use Review\Domain\Severity;

final class ChildDataExposure implements Rule
{
    private const PRIVATE_FIELDS = ['email', 'birth_date', 'last_name', 'full_name', 'school_name', 'city', 'ip_address', 'parent_email'];
    private const SHARED_SCREENS = '/(Classroom|Leaderboard|PublicProfile|Club|Tournament)/';

    public function name(): string
    {
        return 'Child data on shared screens';
    }

    public function check(Change $change): array
    {
        $found = [];
        foreach ($change->inLayer('backend') as $file) {
            if (!preg_match(self::SHARED_SCREENS, $file->path)) {
                continue;
            }
            $leaks = array_intersect_key((new PhpSource($file->content))->arrayKeys(), array_flip(self::PRIVATE_FIELDS));
            if ($leaks) {
                $found[] = new Finding(
                    $this->name(), 'Child safety', Severity::Blocker,
                    'Sends '.implode(', ', array_keys($leaks)).' to other children',
                    'Every classmate who opens this screen receives these fields, even if the page does not draw them.',
                    'On screens other children can see, return only the display name and chess results. Never email, birth date, surname or location.',
                    $file->path, min($leaks),
                );
            }
        }

        return $found;
    }
}
