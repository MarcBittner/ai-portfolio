<?php

declare(strict_types=1);

namespace Safety\Domain;

/** One answer for web, iOS and Android: clients ask, they do not decide. */
final class Permissions
{
    public const FEATURES = [
        'chat_opponents' => 'Chat with opponents',
        'message_strangers' => 'Receive messages from strangers',
        'send_links' => 'Send links',
        'club_posts' => 'Post in clubs',
        'public_profile' => 'Public profile with location',
    ];

    public static function tier(int $accountDays, int $games, bool $everEnforced): string
    {
        if ($accountDays < 7 || $games < 10) {
            return 'new';
        }

        return $accountDays >= 180 && $games >= 200 && !$everEnforced ? 'trusted' : 'established';
    }

    /**
     * @param 'child'|'teen'|'adult' $age
     * @param list<string> $restrictions active enforcement actions
     * @return list<array{feature: string, label: string, allowed: bool, why: string}>
     */
    public function for(string $age, bool $ageChecked, string $tier, array $restrictions): array
    {
        $out = [];
        foreach (self::FEATURES as $key => $label) {
            $why = $this->blockedBy($key, $age, $ageChecked, $tier, $restrictions);
            $out[] = ['feature' => $key, 'label' => $label, 'allowed' => null === $why, 'why' => $why ?? 'Allowed'];
        }

        return $out;
    }

    /** @param list<string> $restrictions */
    private function blockedBy(string $feature, string $age, bool $ageChecked, string $tier, array $restrictions): ?string
    {
        if (\in_array('close_account', $restrictions, true)) {
            return 'Account is closed';
        }
        $chat = \in_array($feature, ['chat_opponents', 'message_strangers', 'send_links', 'club_posts'], true);
        if ($chat && \in_array('restrict_messaging', $restrictions, true)) {
            return 'Messaging turned off by a safety action';
        }
        if ($chat && \in_array('mute_24h', $restrictions, true)) {
            return 'Muted for 24 hours';
        }
        if ('child' === $age) {
            return 'Off for players under 13';
        }
        if ('message_strangers' === $feature && 'teen' === $age) {
            return 'Off for players aged 13 to 17';
        }
        if (\in_array($feature, ['message_strangers', 'public_profile'], true) && !$ageChecked) {
            return 'Needs an age check';
        }
        if ('send_links' === $feature && 'trusted' !== $tier) {
            return 'Unlocks at trusted level';
        }
        if ('club_posts' === $feature && 'new' === $tier) {
            return 'Unlocks after 7 days and 10 games';
        }

        return null;
    }
}
