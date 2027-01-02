<?php

namespace LeadMatching;

/** How a typed value is read. All four rules use this, so none of them fails on a capital letter or a bracket. */
final class Normalizer
{
    public static function email(string $email): string
    {
        return strtolower(preg_replace('/\s+/u', '', $email));
    }

    public static function phone(string $phone): string
    {
        $digits = preg_replace('/\D/', '', $phone);
        return strlen($digits) === 11 && $digits[0] === '1' ? substr($digits, 1) : $digits;
    }

    public static function word(string $name): string
    {
        return preg_replace('/[^\p{L}]/u', '', mb_strtolower($name));
    }

    /** @return array{0:string,1:string} last name and "sr", "jr", "ii", "iii", "iv" or "" */
    public static function last(string $name): array
    {
        if (preg_match('/^(.*?)[\s,]+(sr|jr|ii|iii|iv)\.?\s*$/iu', $name, $m)) {
            return [self::word($m[1]), strtolower($m[2])];
        }
        return [self::word($name), ''];
    }

    /** The answer to "Who will wear the watch?": "" means the person asking. */
    public static function wearer(array $request): string
    {
        $text = trim(mb_strtolower($request['wearer'] ?? ''));
        $text = preg_replace('/^my\s+/u', '', $text);
        $first = self::word($request['first_name'] ?? '');
        $own = [$first, $first . self::last($request['last_name'] ?? '')[0]];
        $word = self::word($text);
        if ($word === '' || in_array($word, ['me', 'myself', 'self', 'i', 'iwill'], true) || in_array($word, $own, true)) {
            return '';
        }
        $relations = ['mom' => 'mother', 'mum' => 'mother', 'mama' => 'mother', 'dad' => 'father', 'papa' => 'father'];
        return $relations[$word] ?? self::word(preg_split('/\s+/u', $text)[0]);
    }
}
