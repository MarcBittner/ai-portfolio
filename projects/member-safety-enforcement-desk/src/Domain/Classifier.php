<?php

declare(strict_types=1);

namespace Safety\Domain;

/**
 * A transparent scorer: each signal that fires has a weight and a sentence a moderator can read.
 * It stands where a trained model would, behind the same contract: score plus reasons.
 */
final class Classifier
{
    public const CATEGORIES = [
        'child_safety' => 'Child safety',
        'harassment' => 'Harassment',
        'spam' => 'Spam and scams',
        'fair_play' => 'Fair play referral',
    ];

    private const PHRASES = [
        'child_safety' => [
            '/\bhow old are you\b|\bwhat grade\b/i' => [0.35, 'Asks the other player their age'],
            '/\b(discord|snapchat|whatsapp|telegram|phone number)\b/i' => [0.40, 'Asks to move the chat off the platform'],
            '/don\'?t tell|our secret|parents? (know|around|home)/i' => [0.55, 'Asks for secrecy from a parent'],
            '/\b(send|share) (me )?(a )?(pic|photo|selfie)/i' => [0.60, 'Asks for a photo'],
        ],
        'harassment' => [
            '/\b(idiot|loser|trash|pathetic|garbage)\b/i' => [0.45, 'Insults the other player'],
            '/\b(quit|uninstall|never play) /i' => [0.30, 'Tells the other player to leave'],
            '/i (will|am going to) (find|follow|report) you/i' => [0.55, 'Threatens to follow the other player'],
        ],
        'spam' => [
            '/https?:\/\/|\bwww\./i' => [0.45, 'Posts an outside link'],
            '/\bfree (diamond|premium|membership|coins)/i' => [0.55, 'Offers something free'],
            '/\b(dm me|click|claim)\b/i' => [0.30, 'Pushes the reader to act'],
        ],
        'fair_play' => [],
    ];

    /**
     * @param list<string> $messages
     * @param array{adultToMinor?: bool, newAccount?: bool, trustedReports?: int, repeats?: int, engineMatch?: float} $facts
     * @return array{score: float, reasons: list<array{text: string, weight: float}>}
     */
    public function score(string $category, array $messages, array $facts): array
    {
        $reasons = [];
        $text = implode("\n", $messages);
        foreach (self::PHRASES[$category] as $pattern => [$weight, $why]) {
            if (preg_match($pattern, $text)) {
                $reasons[] = ['text' => $why, 'weight' => $weight];
            }
        }
        $phrases = \count($reasons);
        if ('child_safety' === $category && ($facts['adultToMinor'] ?? false) && $phrases > 0) {
            $reasons[] = ['text' => 'Adult account writing to a child or teen account', 'weight' => 0.50];
        }
        if (($facts['newAccount'] ?? false) && $phrases > 0) {
            $reasons[] = ['text' => 'Account is less than 7 days old', 'weight' => 0.20];
        }
        $reports = $facts['trustedReports'] ?? 0;
        if ($reports > 0) {
            $reasons[] = ['text' => "$reports report(s) from members with a good reporting record", 'weight' => min(0.6, 0.25 * $reports)];
        }
        $repeats = $facts['repeats'] ?? 0;
        if ($repeats >= 5) {
            $reasons[] = ['text' => "Same message sent to $repeats players", 'weight' => 0.50];
        }
        $match = $facts['engineMatch'] ?? 0.0;
        if ('fair_play' === $category && $match > 0.7) {
            $reasons[] = ['text' => sprintf('Anti-cheat team reports %d%% engine match', (int) round($match * 100)), 'weight' => round(($match - 0.7) * 3, 2)];
        }
        $miss = 1.0;
        foreach ($reasons as $r) {
            $miss *= 1 - min(0.95, $r['weight']);
        }

        return ['score' => round(1 - $miss, 2), 'reasons' => $reasons];
    }
}
