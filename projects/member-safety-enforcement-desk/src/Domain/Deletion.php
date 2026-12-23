<?php

declare(strict_types=1);

namespace Safety\Domain;

/** What happens to each store when a member asks to be deleted. */
final class Deletion
{
    /** @return list<array{store: string, step: 'delete'|'anonymise'|'hold'|'keep', why: string}> */
    public function plan(bool $openCase): array
    {
        $held = ['step' => 'hold', 'why' => 'Held while a safety case is open; deleted when it closes'];
        $gone = ['step' => 'delete', 'why' => 'Removed now'];

        return [
            ['store' => 'Profile'] + $gone,
            ['store' => 'Chat messages'] + ($openCase ? $held : $gone),
            ['store' => 'Abuse reports about the member'] + ($openCase ? $held : ['step' => 'anonymise', 'why' => 'Name removed, outcome kept for repeat-offence checks']),
            ['store' => 'Game records', 'step' => 'anonymise', 'why' => 'Opponents keep their game history'],
            ['store' => 'Billing', 'step' => 'keep', 'why' => 'Tax law retention, access limited to finance'],
        ];
    }
}
