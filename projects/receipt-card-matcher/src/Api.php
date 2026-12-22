<?php

declare(strict_types=1);

namespace Matcher;

final class Api
{
    public function __construct(private readonly Store $store, private readonly Model $model) {}

    /** @return array{0:int,1:array} */
    public function handle(string $method, string $path, array $body): array
    {
        $text = fn (string $k) => is_string($body[$k] ?? null) ? $body[$k] : '';
        try {
            if ($method === 'GET' && $path === '/api/state') {
                return [200, $this->store->state()];
            }
            if ($method !== 'POST') {
                return [404, ['error' => 'Not found']];
            }
            if ($path === '/api/reset') {
                $this->store->reset();
                return [200, ['message' => 'Sample data reset.']];
            }
            if ($path === '/api/feed') {
                $r = $this->store->import($text('csv'));
                return [200, ['message' => "{$r['added']} charges added, {$r['already']} already there."]];
            }
            if ($path === '/api/receipts') {
                $id = $this->store->addReceipt($text('text'));
                return [200, ['message' => "Receipt R$id scanned.", 'id' => $id]];
            }
            if ($path === '/api/export') {
                $r = $this->store->export();
                return [200, $r + ['message' => $r['count'] === 0 ? 'Nothing new to export. No charge is ever sent twice.' : $r['count'] . ($r['count'] === 1 ? ' charge' : ' charges') . ' exported.']];
            }
            if (preg_match('#^/api/receipts/(\d+)/(read-ai|test-reading|attach|reject)$#', $path, $m)) {
                $id = (int) $m[1];
                return [200, match ($m[2]) {
                    'read-ai' => $this->readAi($id),
                    'test-reading' => $this->testReading($id, $text('total')),
                    'attach' => $this->done(fn () => $this->store->attach($id, $text('charge_id'), $text('note')), "R$id attached."),
                    'reject' => $this->done(fn () => $this->store->reject($id, $text('note')), "R$id rejected."),
                }];
            }
            return [404, ['error' => 'Not found']];
        } catch (\InvalidArgumentException $e) {
            return [422, ['error' => $e->getMessage()]];
        } catch (\OutOfRangeException $e) {
            return [404, ['error' => $e->getMessage()]];
        }
    }

    private function done(\Closure $act, string $message): array
    {
        $act();
        return ['message' => $message];
    }

    private function readAi(int $id): array
    {
        $reading = $this->model->read($this->store->receipt($id)['text']);
        if ($reading === null) {
            return ['message' => "The language model did not answer, so R$id keeps the reading it had.", 'accepted' => false, 'problems' => []];
        }
        $problems = $this->store->applyReading($id, $reading);
        return ['accepted' => $problems === [], 'problems' => $problems, 'model' => $reading['model'],
            'message' => $problems === []
                ? "AI reading of R$id checked against the receipt text and accepted."
                : "AI reading of R$id was not used: " . implode(' ', $problems)];
    }

    private function testReading(int $id, string $total): array
    {
        $r = $this->store->receipt($id);
        $cents = Money::cents($total) ?? throw new \InvalidArgumentException('Type an amount such as 48.00.');
        $problems = Reader::problems($r['text'], ['total' => $cents] + $r);
        return ['accepted' => $problems === [], 'problems' => $problems,
            'message' => $problems === [] ? 'That total matches the receipt, so it would be accepted.' : 'Blocked: ' . implode(' ', $problems)];
    }
}
