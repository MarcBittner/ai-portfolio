<?php

declare(strict_types=1);

namespace Safety\Application;

use Safety\Domain\Classifier;
use Safety\Domain\Deletion;
use Safety\Domain\Permissions;
use Safety\Domain\Policy;
use Safety\Infrastructure\Store;

final class Desk
{
    private const ORDER = "CASE category WHEN 'child_safety' THEN 0 ELSE 1 END, score DESC, opened";

    public function __construct(private readonly Store $store, private readonly Permissions $permissions, private readonly Policy $policy, private readonly Deletion $deletion) {}

    public function overview(): array
    {
        $cases = array_map($this->summary(...), $this->store->all("SELECT * FROM cases ORDER BY status = 'closed', ".self::ORDER));
        $count = fn (string $sql): int => (int) ($this->store->one($sql)['n'] ?? 0);
        $total = $count('SELECT COUNT(*) n FROM enforcements');

        return ['cases' => $cases, 'stats' => [
            'open' => $count("SELECT COUNT(*) n FROM cases WHERE status = 'open'"),
            'childSafety' => $count("SELECT COUNT(*) n FROM cases WHERE status = 'open' AND category = 'child_safety'"),
            'awaiting' => $count('SELECT COUNT(*) n FROM enforcements WHERE active = 1 AND confirmed = 0'),
            'reversed' => $count('SELECT COUNT(*) n FROM enforcements WHERE active = 0'),
            'enforced' => $total,
        ]];
    }

    public function case(int $id): ?array
    {
        $c = $this->store->one('SELECT * FROM cases WHERE id = ?', [$id]);
        if (null === $c) {
            return null;
        }

        return $this->summary($c) + [
            'messages' => json_decode($c['messages'], true),
            'reasons' => json_decode($c['reasons'], true),
            'enforcements' => $this->store->all('SELECT id, action, source, active, confirmed FROM enforcements WHERE case_id = ? ORDER BY id', [$id]),
            'history' => $this->store->all('SELECT at, actor, event, detail FROM events WHERE subject = ? ORDER BY id', ["case $id"]),
            'member' => $this->member((int) $c['member_id']),
        ];
    }

    public function member(int $id): ?array
    {
        $m = $this->store->one('SELECT * FROM members WHERE id = ?', [$id]);
        if (null === $m) {
            return null;
        }
        $active = array_column($this->store->all('SELECT action FROM enforcements WHERE member_id = ? AND active = 1', [$id]), 'action');
        $ever = null !== $this->store->one("SELECT 1 FROM enforcements WHERE member_id = ? AND confirmed = 1 AND action <> 'warn' AND active = 1", [$id]);
        $tier = Permissions::tier((int) $m['account_days'], (int) $m['games'], $ever);
        $open = null !== $this->store->one("SELECT 1 FROM cases WHERE member_id = ? AND status = 'open'", [$id]);
        $requested = $this->store->one('SELECT held FROM deletions WHERE member_id = ?', [$id]);

        return [
            'id' => $id, 'handle' => $m['handle'], 'age' => $m['age'], 'ageChecked' => (bool) $m['age_checked'], 'accountDays' => (int) $m['account_days'], 'games' => (int) $m['games'], 'tier' => $tier,
            'permissions' => $this->permissions->for($m['age'], (bool) $m['age_checked'], $tier, $active),
            'deletion' => ['requested' => null !== $requested, 'plan' => $this->deletion->plan($open)],
        ];
    }

    /** @return array{0: int, 1: string|null} HTTP status and refusal */
    public function decide(int $caseId, string $action, string $role, string $note): array
    {
        return $this->store->write(function () use ($caseId, $action, $role, $note): array {
            $c = $this->store->one('SELECT * FROM cases WHERE id = ?', [$caseId]);
            if (null === $c) {
                return [404, 'No such case.'];
            }
            if ('open' !== $c['status']) {
                return [409, 'This case is already closed. Reverse the action if it was wrong.'];
            }
            if (null !== $refusal = $this->policy->refusal($role, $action, $c['category'])) {
                return [403, $refusal];
            }
            if ('' === $note) {
                return [422, 'Write a short note: the next reviewer needs your reason.'];
            }
            $actor = Policy::ROLES[$role];
            $hold = $this->store->one('SELECT * FROM enforcements WHERE case_id = ? AND active = 1 AND confirmed = 0', [$caseId]);
            if (null !== $hold && $hold['action'] !== $action && !$this->policy->mayReverse($role, $hold['action'])) {
                return [403, 'Changing an automatic hold needs the safety specialist role or higher. You may confirm it.'];
            }
            if (null !== $hold && $hold['action'] !== $action) {
                $this->store->run('UPDATE enforcements SET active = 0 WHERE id = ?', [$hold['id']]);
                $this->store->log($actor, 'automatic hold lifted', "case $caseId", Policy::ACTIONS[$hold['action']]);
            }
            if (null !== $hold && $hold['action'] === $action) {
                $this->store->run('UPDATE enforcements SET confirmed = 1 WHERE id = ?', [$hold['id']]);
            } elseif ('dismiss' !== $action) {
                $this->store->run('INSERT INTO enforcements (case_id, member_id, action, source, active, confirmed) VALUES (?,?,?,?,1,1)', [$caseId, $c['member_id'], $action, $actor]);
            }
            $this->store->run("UPDATE cases SET status = 'closed', outcome = ? WHERE id = ?", [$action, $caseId]);
            $this->store->log($actor, 'decision', "case $caseId", Policy::ACTIONS[$action].'. Note: '.$note);

            return [200, null];
        });
    }

    /** @return array{0: int, 1: string|null} */
    public function reverse(int $enforcementId, string $role, string $note): array
    {
        return $this->store->write(function () use ($enforcementId, $role, $note): array {
            $e = $this->store->one('SELECT * FROM enforcements WHERE id = ?', [$enforcementId]);
            if (null === $e) {
                return [404, 'No such action.'];
            }
            if (!$e['active']) {
                return [409, 'This action was already reversed.'];
            }
            if (!$this->policy->mayReverse($role, $e['action'])) {
                return [403, 'Reversing this needs a more senior role.'];
            }
            if ('' === $note) {
                return [422, 'Write a short note: the next reviewer needs your reason.'];
            }
            $this->store->run('UPDATE enforcements SET active = 0 WHERE id = ?', [$enforcementId]);
            $this->store->run("UPDATE cases SET status = 'open', outcome = NULL WHERE id = ?", [$e['case_id']]);
            $this->store->log(Policy::ROLES[$role], 'action reversed', 'case '.$e['case_id'], Policy::ACTIONS[$e['action']].'. Note: '.$note);

            return [200, null];
        });
    }

    /** @return array{0: int, 1: string|null} */
    public function checkAge(int $memberId, string $result): array
    {
        if (!\in_array($result, ['child', 'teen', 'adult'], true)) {
            return [422, 'Unknown age check result.'];
        }

        return $this->store->write(function () use ($memberId, $result): array {
            if (0 === $this->store->run('UPDATE members SET age = ?, age_checked = 1 WHERE id = ?', [$result, $memberId])->rowCount()) {
                return [404, 'No such member.'];
            }
            $this->store->log('age check provider (simulated)', 'age checked', "member $memberId", "result: $result");

            return [200, null];
        });
    }

    /** @return array{0: int, 1: string|null} */
    public function requestDeletion(int $memberId): array
    {
        return $this->store->write(function () use ($memberId): array {
            $member = $this->member($memberId);
            if (null === $member) {
                return [404, 'No such member.'];
            }
            if ($member['deletion']['requested']) {
                return [409, 'Deletion was already requested.'];
            }
            $held = \count(array_filter($member['deletion']['plan'], fn (array $s): bool => 'hold' === $s['step']));
            $this->store->run('INSERT INTO deletions VALUES (?,?)', [$memberId, $held]);
            $this->store->log('privacy workflow', 'deletion requested', "member $memberId", "$held store(s) on hold");

            return [200, null];
        });
    }

    public function audit(): array
    {
        return ['intact' => $this->store->chainIntact(), 'events' => $this->store->all('SELECT at, actor, event, subject, detail, substr(hash, 1, 10) hash FROM events ORDER BY id DESC LIMIT 100')];
    }

    private function summary(array $c): array
    {
        $who = $this->store->one('SELECT handle, age FROM members WHERE id = ?', [$c['member_id']]) ?? [];
        $hold = $this->store->one('SELECT action FROM enforcements WHERE case_id = ? AND active = 1 AND confirmed = 0', [$c['id']]);

        return [
            'id' => (int) $c['id'], 'category' => $c['category'], 'categoryLabel' => Classifier::CATEGORIES[$c['category']],
            'handle' => $who['handle'] ?? '', 'memberId' => (int) $c['member_id'], 'score' => (float) $c['score'],
            'waitingMinutes' => intdiv(time() - (int) $c['opened'], 60), 'status' => $c['status'],
            'outcome' => null === $c['outcome'] ? null : Policy::ACTIONS[$c['outcome']],
            'automaticHold' => null === $hold ? null : Policy::ACTIONS[$hold['action']],
        ];
    }
}
