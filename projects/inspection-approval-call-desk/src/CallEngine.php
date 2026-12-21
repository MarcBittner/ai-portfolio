<?php
declare(strict_types=1);

namespace Mpi;

final class CallEngine
{
    public const TURN_BUDGET_MS = 1200;

    public function __construct(private readonly Db $db, private readonly Dms $dms) {}

    /** Simulated per-turn latency (ASR + model + TTS): deterministic so a run can be compared, not measured on a live model. */
    public static function turnLatencyMs(string $text, string $intent): int
    {
        $base = ['question' => 780, 'approve' => 520, 'decline' => 480, 'callback' => 450, 'stop' => 300, 'unclear' => 700][$intent] ?? 600;
        return $base + (crc32($text) % 260) + 2 * strlen($text);
    }

    public static function quietHours(int $tzOffset, int $utcHour): bool
    {
        $local = (($utcHour + $tzOffset) % 24 + 24) % 24;
        return $local < 8 || $local >= 21;
    }

    public function run(string $roId, array $replies, ?int $utcHour = null, bool $flakyDms = false): array
    {
        $ro = Inspections::get($roId);
        if (count($replies) > 12) {
            throw new \InvalidArgumentException('at most 12 customer replies');
        }
        $utcHour ??= (int) gmdate('G');
        $turns = [];
        if (self::quietHours($ro['tz_offset'], $utcHour)) {
            return $this->finish($roId, $ro, $turns, [], [], 'suppressed_quiet_hours', $flakyDms, 'Customer local time is outside 8:00-21:00; the call is not placed and a text is queued for the morning.');
        }

        $items = $ro['items'];
        $order = array_column($items, 'id');
        usort($items, static fn (array $a, array $b): int => ['red' => 0, 'yellow' => 1, 'green' => 2][$a['severity']] <=> ['red' => 0, 'yellow' => 1, 'green' => 2][$b['severity']]);
        $approved = $declined = [];
        $current = $items[0]['id'];
        $turns[] = ['who' => 'agent', 'text' => $this->open($ro, $items[0]), 'ms' => 0, 'intent' => null];
        $outcome = 'no_answer';

        foreach ($replies as $reply) {
            $reply = trim((string) $reply);
            if ($reply === '') {
                continue;
            }
            $intent = Intent::classify($reply);
            $ms = self::turnLatencyMs($reply, $intent);
            $turns[] = ['who' => 'customer', 'text' => $reply, 'ms' => 0, 'intent' => $intent];
            $by = array_column($ro['items'], null, 'id');
            $targets = Intent::targets($reply, $ro['items'], $current);

            if ($intent === Intent::STOP) {
                $turns[] = ['who' => 'agent', 'text' => 'Understood, I have taken you off our call and text list. Goodbye.', 'ms' => $ms, 'intent' => null];
                $outcome = 'opted_out';
                break;
            }
            if ($intent === Intent::CALLBACK) {
                $turns[] = ['who' => 'agent', 'text' => 'No problem, I will have ' . $ro['advisor'] . ' follow up by text with the results.', 'ms' => $ms, 'intent' => null];
                $outcome = 'callback_requested';
                break;
            }
            if ($intent === Intent::QUESTION) {
                $it = $by[$targets[0] ?? $current];
                $turns[] = ['who' => 'agent', 'text' => sprintf('The %s is $%.2f. We flagged it %s because %s.', $it['name'], $it['price'], $it['severity'], $it['why']), 'ms' => $ms, 'intent' => null];
                continue;
            }
            if ($intent === Intent::APPROVE || $intent === Intent::DECLINE) {
                foreach ($targets as $tid) {
                    if (!in_array($tid, $approved, true) && !in_array($tid, $declined, true)) {
                        $intent === Intent::APPROVE ? $approved[] = $tid : $declined[] = $tid;
                    }
                }
                $pending = array_values(array_filter($items, static fn (array $i): bool => !in_array($i['id'], $approved, true) && !in_array($i['id'], $declined, true)));
                $verb = $intent === Intent::APPROVE ? 'Approved' : 'Noted, skipping';
                if ($pending === []) {
                    $turns[] = ['who' => 'agent', 'text' => "$verb. That covers everything, I will send this to " . $ro['advisor'] . ' now.', 'ms' => $ms, 'intent' => null];
                    break;
                }
                $current = $pending[0]['id'];
                $turns[] = ['who' => 'agent', 'text' => "$verb. Next, " . $pending[0]['name'] . ': ' . $pending[0]['why'] . sprintf(', $%.2f. Do you want us to do it?', $pending[0]['price']), 'ms' => $ms, 'intent' => null];
                continue;
            }
            $turns[] = ['who' => 'agent', 'text' => 'Sorry, I did not catch that. Do you want us to go ahead with the ' . $by[$current]['name'] . '?', 'ms' => $ms, 'intent' => null];
        }

        if ($outcome === 'no_answer') {
            $outcome = match (true) {
                $approved !== [] && $declined !== [] => 'partial_approval',
                $approved !== [] => 'approved',
                $declined !== [] => 'declined',
                default => 'no_decision',
            };
        }
        return $this->finish($roId, $ro, $turns, $approved, $declined, $outcome, $flakyDms, null);
    }

    private function finish(string $roId, array $ro, array $turns, array $approved, array $declined, string $outcome, bool $flaky, ?string $note): array
    {
        $by = array_column($ro['items'], null, 'id');
        $total = array_sum(array_map(static fn (string $id): float => $by[$id]['price'], $approved));
        $ms = array_column($turns, 'ms');
        $max = $ms === [] ? 0 : max($ms);
        $write = ['status' => 'not_needed', 'attempts' => []];
        if ($approved !== [] || $declined !== []) {
            $key = hash('sha256', $roId . '|' . implode(',', $approved) . '|' . implode(',', $declined));
            $write = $this->dms->writeBack($roId, $approved, $declined, $key, $flaky);
            $write['idempotency_key'] = substr($key, 0, 16);
        }
        $callId = $this->db->recordCall([
            'ro_id' => $roId, 'outcome' => $outcome, 'turns' => count($turns), 'max_turn_ms' => $max,
            'total_ms' => array_sum($ms), 'approved_total' => $total, 'over_budget' => $max > self::TURN_BUDGET_MS,
        ]);
        return [
            'call_id' => $callId, 'ro_id' => $roId, 'customer' => $ro['customer'], 'vehicle' => $ro['vehicle'], 'outcome' => $outcome, 'note' => $note,
            'turns' => $turns, 'approved' => $approved, 'declined' => $declined, 'approved_total' => round($total, 2),
            'max_turn_ms' => $max, 'turn_budget_ms' => self::TURN_BUDGET_MS, 'over_budget' => $max > self::TURN_BUDGET_MS, 'dms' => $write,
        ];
    }

    private function open(array $ro, array $first): string
    {
        $sev = ['red' => 'needs attention now', 'yellow' => 'will need attention soon', 'green' => 'is a minor item'][$first['severity']];
        return sprintf('Hi %s, this is the service assistant for your %s. Your inspection is done. The first thing: the %s %s, because %s. It is $%.2f. Do you want us to do it?',
            $ro['customer'], $ro['vehicle'], $first['name'], $sev, $first['why'], $first['price']);
    }
}
