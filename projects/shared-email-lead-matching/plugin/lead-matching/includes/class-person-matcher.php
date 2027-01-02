<?php

namespace LeadMatching;

/**
 * "Is this the same PERSON?" Asked only for a press that is new, and answered by the rule the site owner chose.
 * An entry is what the sales team calls once. A rule answers "same" (join that entry), "new", or, for the name
 * rule only, "unclear": a separate entry with a note, because calling twice costs less than never calling.
 */
final class PersonMatcher
{
    public const RULES = ['email', 'phone', 'either', 'name'];

    private const NAMES = [
        'william will bill billy willie', 'margaret peggy peg meg maggie marge', 'robert bob bobby rob bert',
        'elizabeth betsy betty liz beth eliza libby', 'richard dick rick rich', 'dorothy dot dottie',
        'james jim jimmy', 'barbara barb babs', 'charles chuck charlie', 'katherine catherine kay kate kathy katie',
        'edward ed eddie ted ned', 'theodore ted teddy theo', 'john jack johnny', 'francis frank',
        'frances fran', 'harold hal harry', 'henry hank harry', 'joseph joe joey', 'josephine josie jo',
        'virginia ginny', 'lawrence larry', 'eugene gene', 'anthony tony', 'patricia pat patty trish',
        'patrick pat paddy', 'susan sue susie', 'suzanne sue suzy', 'deborah deb debbie', 'thomas tom tommy',
        'michael mike mick', 'donald don', 'ronald ron ronnie', 'kenneth ken kenny', 'gerald gerry jerry',
        'jerome jerry', 'raymond ray', 'leonard len lenny', 'stanley stan', 'albert al bert', 'alfred al fred',
        'frederick fred freddie', 'daniel dan danny', 'david dave', 'stephen steven steve', 'samuel sam',
        'nancy nan', 'ann anne annie nan', 'jennifer jen jenny', 'judith judy', 'nicholas nick', 'benjamin ben',
        'andrew andy drew', 'christopher chris', 'christine chris chrissy tina', 'matthew matt', 'walter walt wally',
        'arthur art', 'herbert herb bert', 'vincent vince', 'gregory greg', 'timothy tim', 'rebecca becky',
        'cynthia cindy', 'pamela pam', 'sandra sandy', 'florence flo', 'beverly bev', 'geraldine gerry',
    ];

    /** Runs the requests in order, as the worker does. */
    public static function runAll(string $rule, array $requests): array
    {
        $entries = [];
        $out = [];
        foreach (array_values($requests) as $i => $request) {
            $decision = self::decide($rule, $request, $entries);
            $key = $decision['entry'] ?? "e$i";
            $entries[$key][] = $request;
            $out[] = ['entry' => $key] + $decision;
        }
        return $out;
    }

    /**
     * @param array<string,array> $entries entry key => its requests, oldest entry first
     * @return array{entry:?string,verdict:string,maybe:array,why:string} entry null means a new one
     */
    public static function decide(string $rule, array $request, array $entries): array
    {
        if ($rule !== 'name') {
            foreach ($entries as $key => $requests) {
                foreach ($requests as $other) {
                    $email = self::shares('email', $request, $other);
                    $phone = self::shares('phone', $request, $other);
                    if (($rule === 'email' && $email) || ($rule === 'phone' && $phone) || ($rule === 'either' && ($email || $phone))) {
                        return ['entry' => (string) $key, 'verdict' => 'same', 'maybe' => [], 'why' => $rule];
                    }
                }
            }
            return ['entry' => null, 'verdict' => 'new', 'maybe' => [], 'why' => ''];
        }

        $same = $unclear = [];
        foreach ($entries as $key => $requests) {
            $touches = false;
            foreach ($requests as $other) {
                $touches = $touches || self::shares('email', $request, $other) || self::shares('phone', $request, $other);
            }
            if (!$touches) {
                continue;
            }
            $verdicts = [];
            foreach ($requests as $other) {
                [$verdict, $why] = self::compare($request, $other);
                $verdicts[$verdict] = $why;
            }
            if (isset($verdicts['different'])) {
                continue;
            }
            if (isset($verdicts['same'])) {
                $same[(string) $key] = $verdicts['same'];
            } else {
                $unclear[(string) $key] = $verdicts['unclear'];
            }
        }
        if (count($same) === 1) {
            return ['entry' => (string) array_key_first($same), 'verdict' => 'same', 'maybe' => [], 'why' => 'name'];
        }
        if ($same || $unclear) {
            $all = $same + $unclear;
            $why = count($same) > 1 ? 'Two entries fit equally well.' : reset($unclear);
            return ['entry' => null, 'verdict' => 'unclear', 'maybe' => array_map('strval', array_keys($all)), 'why' => $why];
        }
        return ['entry' => null, 'verdict' => 'new', 'maybe' => [], 'why' => ''];
    }

    public static function shares(string $field, array $a, array $b): bool
    {
        $x = Normalizer::$field($a[$field] ?? '');
        return $x !== '' && $x === Normalizer::$field($b[$field] ?? '');
    }

    /** @return array{0:string,1:string} "same", "unclear" or "different", and why in plain words */
    public static function compare(array $a, array $b): array
    {
        [$lastA, $suffixA] = Normalizer::last($a['last_name'] ?? '');
        [$lastB, $suffixB] = Normalizer::last($b['last_name'] ?? '');
        $firstA = Normalizer::word($a['first_name'] ?? '');
        $firstB = Normalizer::word($b['first_name'] ?? '');
        $unsure = '';

        if ($suffixA !== '' && $suffixB !== '' && $suffixA !== $suffixB) {
            return ['different', 'One name ends in ' . ucfirst($suffixA) . '., the other in ' . ucfirst($suffixB) . '.'];
        }
        if ($suffixA !== $suffixB) {
            $unsure = 'Only one of the two names has Sr. or Jr. after it.';
        }

        $wearerA = Normalizer::wearer($a);
        $wearerB = Normalizer::wearer($b);
        // "Myself" and that person's own first name are one wearer.
        if ($wearerA !== $wearerB && !self::sameFirst($wearerA ?: $firstA, $wearerB ?: $firstB)) {
            $words = ['mother', 'father', 'wife', 'husband'];
            if ($wearerA !== '' && $wearerB !== '' && (in_array($wearerA, $words, true) || in_array($wearerB, $words, true))) {
                $unsure = 'One request names the wearer, the other says who they are.';
            } else {
                return ['different', 'The watch is for two different people.'];
            }
        }

        if ($lastA !== $lastB && !self::oneSlip($lastA, $lastB)) {
            if ($firstA === $firstB && self::shares('email', $a, $b) && self::shares('phone', $a, $b)) {
                $unsure = 'Same first name, email and phone, but another last name.';
            } else {
                return ['different', 'The last names differ.'];
            }
        }

        if (!self::sameFirst($firstA, $firstB)) {
            $initial = mb_strlen($firstA) === 1 ? [$firstA, $firstB] : (mb_strlen($firstB) === 1 ? [$firstB, $firstA] : null);
            if ($initial && in_array($initial[0], array_map(fn ($n) => mb_substr($n, 0, 1), self::variants($initial[1])), true)) {
                $unsure = 'Only a first initial, ' . mb_strtoupper($initial[0]) . '., which could be more than one person.';
            } elseif (self::oneSlip($firstA, $firstB)) {
                $unsure = 'The first names differ by one letter.';
            } else {
                return ['different', 'The first names differ.'];
            }
        }
        return $unsure === '' ? ['same', 'name'] : ['unclear', $unsure];
    }

    private static function variants(string $name): array
    {
        $out = [$name];
        foreach (self::NAMES as $group) {
            $names = explode(' ', $group);
            if (in_array($name, $names, true)) {
                $out = array_merge($out, $names);
            }
        }
        return $out;
    }

    private static function sameFirst(string $a, string $b): bool
    {
        if ($a === $b) {
            return true;
        }
        if ($a === '' || $b === '') {
            return false;
        }
        foreach (self::NAMES as $group) {
            $names = explode(' ', $group);
            if (in_array($a, $names, true) && in_array($b, $names, true)) {
                return true;
            }
        }
        return false;
    }

    /** One letter wrong, missing or added, or two neighbours swapped. Short names are left alone. */
    private static function oneSlip(string $a, string $b): bool
    {
        if (strlen($a) < 4 || strlen($b) < 4 || $a === $b) {
            return false;
        }
        if (levenshtein($a, $b) === 1) {
            return true;
        }
        if (strlen($a) !== strlen($b)) {
            return false;
        }
        for ($i = 0; $i < strlen($a) - 1; $i++) {
            if ($a[$i] !== $b[$i]) {
                return $a[$i] === $b[$i + 1] && $a[$i + 1] === $b[$i] && substr($a, $i + 2) === substr($b, $i + 2);
            }
        }
        return false;
    }
}
