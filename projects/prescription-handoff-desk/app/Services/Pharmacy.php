<?php

namespace App\Services;

use Illuminate\Support\Facades\DB;

/** Stands in for the third-party pharmacy API so each failure can be chosen on screen. */
class Pharmacy
{
    public const MODES = ['ok', 'reply_lost', 'down', 'reject'];

    public function mode(): string
    {
        return DB::table('settings')->where('key', 'pharmacy_mode')->value('value') ?? 'ok';
    }

    public function setMode(string $mode): void
    {
        DB::table('settings')->updateOrInsert(['key' => 'pharmacy_mode'], ['value' => $mode]);
    }

    /** @return string accepted | already_received | timeout | unavailable | rejected */
    public function submit(string $messageId): string
    {
        $mode = $this->mode();
        if ($mode === 'down') {
            return 'unavailable';
        }
        if ($mode === 'reject') {
            return 'rejected';
        }
        $seen = DB::table('pharmacy_inbox')->where('message_id', $messageId)->increment('times_received');
        if ($seen) {
            return 'already_received';
        }
        DB::table('pharmacy_inbox')->insert(['message_id' => $messageId]);

        return $mode === 'reply_lost' ? 'timeout' : 'accepted';
    }
}
