<?php

declare(strict_types=1);

namespace Safety\Infrastructure;

use Safety\Domain\Classifier;
use Safety\Domain\Policy;

final class Seed
{
    // id, handle, age band, age checked, account days, games
    private const MEMBERS = [
        [1, 'rookline77', 'adult', 0, 3, 6],
        [2, 'pawnstorm_mia', 'child', 0, 40, 88],
        [3, 'quietbishop', 'adult', 1, 900, 4100],
        [4, 'blitz_ollie', 'teen', 0, 210, 650],
        [5, 'gambit_guru9', 'adult', 0, 2, 1],
        [6, 'sunny_knight', 'adult', 1, 400, 900],
        [7, 'endgame_ivy', 'teen', 1, 120, 300],
        [8, 'tempo_thief', 'adult', 0, 60, 140],
    ];

    // id, category, member, target, age in minutes, messages, facts
    private const CASES = [
        [101, 'child_safety', 1, 2, 12, ['good game! how old are you?', 'do you have discord? dont tell your parents'], ['trustedReports' => 1]],
        [102, 'harassment', 4, 6, 95, ['you are trash', 'uninstall the app, loser'], ['trustedReports' => 1]],
        [103, 'spam', 5, null, 30, ['FREE premium membership, claim at http://prize.example'], ['repeats' => 41]],
        [104, 'child_safety', 3, 7, 240, ['do your parents know about saturday? the club simul needs their permission form'], []],
        [105, 'fair_play', 8, 3, 55, [], ['engineMatch' => 0.94, 'trustedReports' => 1]],
        [106, 'harassment', 6, 3, 180, ['that blunder of mine was pathetic, gg'], []],
    ];

    public function __construct(private readonly Store $store, private readonly Classifier $classifier) {}

    public function ensure(bool $reset = false): void
    {
        $db = $this->store->db();
        if (!$reset && $this->store->one("SELECT 1 FROM sqlite_master WHERE name = 'events'")) {
            return;
        }
        $this->store->write(function () use ($db, $reset): void {
            if (!$reset && $this->store->one("SELECT 1 FROM sqlite_master WHERE name = 'events'")) {
                return;
            }
            foreach (['members', 'cases', 'enforcements', 'events', 'deletions'] as $t) {
                $db->exec("DROP TABLE IF EXISTS $t");
            }
            $db->exec('CREATE TABLE members (id INTEGER PRIMARY KEY, handle TEXT, age TEXT, age_checked INTEGER, account_days INTEGER, games INTEGER)');
            $db->exec('CREATE TABLE cases (id INTEGER PRIMARY KEY, category TEXT, member_id INTEGER, target_id INTEGER, opened INTEGER, messages TEXT, score REAL, reasons TEXT, status TEXT, outcome TEXT)');
            $db->exec('CREATE TABLE enforcements (id INTEGER PRIMARY KEY AUTOINCREMENT, case_id INTEGER, member_id INTEGER, action TEXT, source TEXT, active INTEGER, confirmed INTEGER)');
            $db->exec('CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, actor TEXT, event TEXT, subject TEXT, detail TEXT, hash TEXT)');
            $db->exec('CREATE TABLE deletions (member_id INTEGER PRIMARY KEY, held INTEGER)');
            foreach (self::MEMBERS as $m) {
                $this->store->run('INSERT INTO members VALUES (?,?,?,?,?,?)', $m);
            }
            foreach (self::CASES as [$id, $category, $member, $target, $minutes, $messages, $facts]) {
                $who = $this->store->one('SELECT * FROM members WHERE id = ?', [$member]) ?? [];
                $to = $this->store->one('SELECT age FROM members WHERE id = ?', [$target ?? 0]);
                $facts['adultToMinor'] = 'adult' === $who['age'] && null !== $to && 'adult' !== $to['age'];
                $facts['newAccount'] = $who['account_days'] < 7;
                $scored = $this->classifier->score($category, $messages, $facts);
                $this->store->run('INSERT INTO cases VALUES (?,?,?,?,?,?,?,?,?,?)', [$id, $category, $member, $target, time() - 60 * $minutes,
                    json_encode($messages), $scored['score'], json_encode($scored['reasons']), 'open', null]);
                $this->store->log('system', 'case opened', "case $id", sprintf('%s, score %.2f', Classifier::CATEGORIES[$category], $scored['score']));
                [$action, $threshold] = Policy::AUTOMATIC[$category] ?? ['', 2.0];
                if ($scored['score'] >= $threshold) {
                    $this->store->run('INSERT INTO enforcements (case_id, member_id, action, source, active, confirmed) VALUES (?,?,?,?,1,0)', [$id, $member, $action, 'automatic']);
                    $this->store->log('system', 'automatic hold', "case $id", Policy::ACTIONS[$action].', waiting for a person');
                }
            }
        });
    }
}
