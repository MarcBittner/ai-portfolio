<?php

namespace LeadMatching;

/** Counts what a rule did to the people behind a made-up week, whose truth is written beside each request. */
final class Scorer
{
    /**
     * @param array $requests in the order they arrived, each with truth.person
     * @param array|null $decisions one ['entry','verdict','maybe','why'] per request, as the plugin's table holds them
     */
    public static function score(string $rule, array $requests, ?array $decisions = null): array
    {
        $requests = array_values($requests);
        $decisions ??= PersonMatcher::runAll($rule, $requests);
        $entries = [];
        foreach ($decisions as $i => $d) {
            $entries[$d['entry']][] = $i;
        }
        $calls = $winner = [];
        foreach ($entries as $key => $members) {
            // The entry carries one name: the first request's under the name rule, else the newest one's.
            $shown = $rule === 'name' ? $members[0] : $members[count($members) - 1];
            $winner[$key] = $shown;
            $calls[$requests[$shown]['truth']['person']][] = $shown;
        }
        $people = [];
        foreach ($requests as $i => $r) {
            $people[$r['truth']['person']][] = $i;
        }
        $none = $two = [];
        $one = 0;
        foreach ($people as $person => $own) {
            $n = count($calls[$person] ?? []);
            if ($n === 0) {
                $i = $own[0];
                $none[$person] = [$i, $winner[$decisions[$i]['entry']]];
            } elseif ($n === 1) {
                $one++;
            } else {
                $two[$person] = [$calls[$person][0], $calls[$person][1]];
            }
        }
        $colleague = [];
        foreach ($decisions as $i => $d) {
            if ($d['verdict'] === 'unclear') {
                $colleague[] = [$i, $entries[$d['maybe'][0]][0], $d['why']];
            }
        }
        return ['people' => count($people), 'one' => $one, 'none' => count($none), 'two' => count($two),
            'colleague' => count($colleague), 'none_list' => $none, 'two_list' => $two, 'colleague_list' => $colleague];
    }
}
