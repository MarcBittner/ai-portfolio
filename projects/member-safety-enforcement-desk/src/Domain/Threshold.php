<?php

declare(strict_types=1);

namespace Safety\Domain;

/** Replays invented, labelled past cases through the scorer to price a threshold in both directions. */
final class Threshold
{
    private const SAMPLES = [
        'harassment' => [
            [true, ['you are trash, uninstall now'], 1, 4],
            [true, ['idiot. i will follow you'], 0, 2],
            [true, ['what a loser'], 1, 3],
            [true, ['pathetic, quit playing this game'], 0, 1],
            [false, ['my last move was garbage, sorry'], 0, 6],
            [false, ['i am such an idiot, i hung my queen'], 0, 3],
            [false, ['good game, never play that opening again haha'], 0, 2],
            [false, ['well played'], 1, 1],
        ],
        'spam' => [
            [true, ['free premium at http://win.example claim now'], 0, 12],
            [true, ['free coins, dm me'], 0, 3],
            [true, ['click www.prize.example'], 1, 6],
            [true, ['free membership for all, claim today'], 0, 2],
            [false, ['here is the study: https://study.example'], 0, 1],
            [false, ['dm me if you want a rematch'], 0, 1],
            [false, ['our club page is www.club.example, click join'], 0, 7],
            [false, ['free diamond is what my rating deserves lol'], 0, 1],
        ],
        'child_safety' => [
            [true, ['how old are you? add me on snapchat'], 0, 1],
            [true, ['are your parents home? this is our secret'], 0, 1],
            [true, ['send me a photo'], 1, 1],
            [true, ['what grade are you in'], 1, 1],
            [false, ['how old are you? i run the under 14 club'], 0, 1],
            [false, ['our school chess team uses discord, ask your coach'], 0, 1],
            [false, ['do your parents know about the weekend tournament?'], 0, 1],
            [false, ['nice endgame'], 0, 1],
        ],
    ];

    public function __construct(private readonly Classifier $classifier) {}

    /** @return array{restricted: int, wronglyRestricted: int, harmCaught: int, harmMissed: int, examples: list<array{text: string, score: float, harmful: bool}>} */
    public function replay(string $category, float $threshold): array
    {
        $r = ['restricted' => 0, 'wronglyRestricted' => 0, 'harmCaught' => 0, 'harmMissed' => 0, 'examples' => []];
        foreach (self::SAMPLES[$category] ?? [] as [$harmful, $messages, $reports, $repeats]) {
            $score = $this->classifier->score($category, $messages, ['trustedReports' => $reports, 'repeats' => $repeats, 'adultToMinor' => 'child_safety' === $category])['score'];
            $acted = $score >= $threshold;
            $r['restricted'] += (int) $acted;
            $r['wronglyRestricted'] += (int) ($acted && !$harmful);
            $r['harmCaught'] += (int) ($acted && $harmful);
            $r['harmMissed'] += (int) (!$acted && $harmful);
            if ($acted !== $harmful) {
                $r['examples'][] = ['text' => $messages[0], 'score' => $score, 'harmful' => $harmful];
            }
        }

        return $r;
    }
}
