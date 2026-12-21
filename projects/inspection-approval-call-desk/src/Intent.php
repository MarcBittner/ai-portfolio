<?php
declare(strict_types=1);

namespace Mpi;

final class Intent
{
    public const STOP = 'stop';
    public const CALLBACK = 'callback';
    public const QUESTION = 'question';
    public const APPROVE = 'approve';
    public const DECLINE = 'decline';
    public const UNCLEAR = 'unclear';

    /** Order matters: opt-out wins over everything, then callback, then a question, then decline before approve ("no, skip it"). */
    public static function classify(string $reply): string
    {
        $t = strtolower($reply);
        return match (true) {
            (bool) preg_match('/\b(stop|unsubscribe|do not call|don\'t call|remove me)\b/', $t) => self::STOP,
            (bool) preg_match('/\b(call (me )?back|later|driving|busy|after \d)/', $t) => self::CALLBACK,
            str_contains($t, '?') || (bool) preg_match('/\b(how much|why|what|which|price|cost)\b/', $t) => self::QUESTION,
            (bool) preg_match('/\b(no|skip|decline|not now|pass|don\'t)\b/', $t) && !preg_match('/\byes\b/', $t) => self::DECLINE,
            (bool) preg_match('/\b(yes|yeah|ok|okay|sure|go ahead|do it|approve|replace)\b/', $t) => self::APPROVE,
            default => self::UNCLEAR,
        };
    }

    /** Items a reply refers to; falls back to the item currently being discussed. */
    public static function targets(string $reply, array $items, ?string $current): array
    {
        $t = strtolower($reply);
        $hit = [];
        foreach ($items as $it) {
            foreach (explode(' ', $it['id']) as $key) {
                if ($key !== '' && str_contains($t, rtrim($key, 's'))) {
                    $hit[] = $it['id'];
                    break;
                }
            }
        }
        if ($hit === [] && $current !== null) {
            return [$current];
        }
        return array_values(array_unique($hit));
    }
}
