<?php

declare(strict_types=1);

namespace Safety\Domain;

/** Who may do what, and what the system may do on its own. */
final class Policy
{
    public const ROLES = ['support' => 'Support agent', 'specialist' => 'Safety specialist', 'lead' => 'Safety lead'];

    public const ACTIONS = [
        'dismiss' => 'No violation',
        'warn' => 'Warn',
        'mute_24h' => 'Mute chat for 24 hours',
        'restrict_messaging' => 'Turn off messaging',
        'close_account' => 'Close account',
    ];

    private const MINIMUM = ['dismiss' => 'support', 'warn' => 'support', 'mute_24h' => 'support', 'restrict_messaging' => 'specialist', 'close_account' => 'lead'];

    private const RANK = ['support' => 1, 'specialist' => 2, 'lead' => 3];

    /** Automatic actions must be reversible, and a child safety case always waits for a person after the hold. */
    public const AUTOMATIC = ['spam' => ['mute_24h', 0.80], 'harassment' => ['mute_24h', 0.90], 'child_safety' => ['restrict_messaging', 0.85]];

    /** Returns null when allowed, otherwise the sentence to show. */
    public function refusal(string $role, string $action, string $category): ?string
    {
        if (!isset(self::RANK[$role], self::MINIMUM[$action])) {
            return 'Unknown role or action.';
        }
        if ('dismiss' === $action && 'child_safety' === $category && self::RANK[$role] < self::RANK['specialist']) {
            return 'A child safety case can only be dismissed by a safety specialist or lead.';
        }
        if (self::RANK[$role] < self::RANK[self::MINIMUM[$action]]) {
            return sprintf('%s needs the %s role or higher.', self::ACTIONS[$action], strtolower(self::ROLES[self::MINIMUM[$action]]));
        }

        return null;
    }

    public function mayReverse(string $role, string $action): bool
    {
        $need = 'close_account' === $action ? 'lead' : 'specialist';

        return (self::RANK[$role] ?? 0) >= self::RANK[$need];
    }
}
