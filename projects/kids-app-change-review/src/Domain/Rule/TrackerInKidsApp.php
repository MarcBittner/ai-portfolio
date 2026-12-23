<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

use Review\Domain\Change;
use Review\Domain\Finding;
use Review\Domain\Severity;

final class TrackerInKidsApp implements Rule
{
    private const SDKS = 'FirebaseAnalytics|Amplitude|Mixpanel|FacebookCore|AppsFlyer|Adjust|Segment';

    public function name(): string
    {
        return 'Third-party tracking in a kids app';
    }

    public function check(Change $change): array
    {
        $found = [];
        foreach ($change->inLayer('web', 'ios', 'android') as $file) {
            if (preg_match('/^\s*import\s[^\n]*?('.self::SDKS.')[^\n]*$/mi', $file->content, $m)) {
                $found[] = new Finding(
                    $this->name(), 'Privacy', Severity::Blocker,
                    'Adds the '.$m[1].' tracking library to a screen children use',
                    'Sending a child\'s activity to another company needs verified parental consent under children\'s privacy law.',
                    'No third-party analytics or advertising libraries in child screens. Record events with our own server.',
                    $file->path, $file->lineOf(trim($m[0])),
                );
            }
        }

        return $found;
    }
}
