<?php

use LeadMatching\PersonMatcher;
use LeadMatching\Scorer;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

/** "Is this the same PERSON?" Every case in data/cases.json was written with its answer before the matcher. */
final class PersonMatcherTest extends TestCase
{
    public static function cases(): iterable
    {
        $file = json_decode(file_get_contents(__DIR__ . '/../../data/cases.json'), true, 512, JSON_THROW_ON_ERROR);
        foreach ($file['cases'] as $case) {
            yield $case['name'] => [$case];
        }
    }

    #[DataProvider('cases')]
    public function testTheNameRuleGivesTheWrittenAnswer(array $case): void
    {
        $run = PersonMatcher::runAll('name', $case['requests']);
        foreach ($case['people'] as $i => $person) {
            foreach ($case['people'] as $j => $other) {
                if ($j <= $i || in_array($i, $case['unclear'], true) || in_array($j, $case['unclear'], true)) {
                    continue;
                }
                $this->assertSame($person === $other, $run[$i]['entry'] === $run[$j]['entry'], "requests $i and $j");
            }
        }
        foreach ($run as $i => $decision) {
            $unclear = in_array($i, $case['unclear'], true);
            $this->assertSame($unclear, $decision['verdict'] === 'unclear', "request $i");
            if ($unclear) {
                $this->assertNotEmpty($decision['maybe']);
                $this->assertNotContains($decision['entry'], array_column(array_slice($run, 0, $i), 'entry'), 'stays a separate entry');
            }
        }
    }

    #[DataProvider('cases')]
    public function testEachRuleLosesExactlyThePeopleWrittenDown(array $case): void
    {
        foreach (PersonMatcher::RULES as $rule) {
            $requests = [];
            foreach ($case['requests'] as $i => $r) {
                $requests[] = $r + ['truth' => ['person' => $case['people'][$i]]];
            }
            $score = Scorer::score($rule, $requests);
            $this->assertSame($case['lost'][$rule], $score['none'], "rule $rule");
        }
    }

    public function testFormattingNeverCountsAgainstAnyRule(): void
    {
        $a = ['first_name' => 'Ada', 'last_name' => 'Holt', 'email' => 'ada@example.com', 'phone' => '(212) 555-0150', 'wearer' => ''];
        $b = ['first_name' => 'ADA', 'last_name' => 'holt ', 'email' => ' Ada@Example.COM', 'phone' => '+1 212 555 0150', 'wearer' => 'myself'];
        foreach (PersonMatcher::RULES as $rule) {
            $run = PersonMatcher::runAll($rule, [$a, $b]);
            $this->assertSame($run[0]['entry'], $run[1]['entry'], $rule);
        }
    }

    public function testARelativeAskingForSomebodyIsNotCalledTwoDifferentWearers(): void
    {
        $mother = ['first_name' => 'Helen', 'last_name' => 'Ash', 'email' => 'h@example.com', 'phone' => '2125550170', 'wearer' => ''];
        $son = ['first_name' => 'Victor', 'last_name' => 'Ash', 'email' => 'v@example.com', 'phone' => '2125550170', 'wearer' => 'Helen'];
        $this->assertSame(['different', 'The first names differ.'], PersonMatcher::compare($son, $mother));
    }

    public function testTwoEntriesThatBothFitGoToAColleague(): void
    {
        $base = ['first_name' => 'Ada', 'last_name' => 'Holt', 'wearer' => ''];
        $run = PersonMatcher::runAll('name', [
            $base + ['email' => 'one@example.com', 'phone' => '212-555-0151'],
            $base + ['email' => 'two@example.com', 'phone' => '212-555-0152'],
            $base + ['email' => 'one@example.com', 'phone' => '212-555-0152'],
        ]);
        $this->assertSame('unclear', $run[2]['verdict']);
        $this->assertCount(2, $run[2]['maybe']);
    }
}
