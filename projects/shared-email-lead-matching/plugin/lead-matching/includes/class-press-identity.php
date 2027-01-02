<?php

namespace LeadMatching;

/**
 * "Is this the same PRESS of the button?" The form gets a random id when it opens and sends it along.
 * Only that id decides; nothing here looks at who the person is.
 */
final class PressIdentity
{
    public const FIELDS = ['first_name', 'last_name', 'email', 'phone', 'street', 'wearer', 'utm_source', 'utm_medium', 'utm_campaign'];

    public static function valid(string $id): bool
    {
        return (bool) preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i', $id);
    }

    public static function hash(array $fields): string
    {
        $values = [];
        foreach (self::FIELDS as $name) {
            $values[$name] = (string) ($fields[$name] ?? '');
        }
        return hash('sha256', json_encode($values));
    }

    /** @return string "new", "repeat" (say thank you again) or "conflict" (refuse, never overwrite) */
    public static function decide(?string $storedHash, string $newHash): string
    {
        if ($storedHash === null) {
            return 'new';
        }
        return hash_equals($storedHash, $newHash) ? 'repeat' : 'conflict';
    }
}
