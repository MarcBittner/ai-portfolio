<?php

declare(strict_types=1);

namespace Desk;

use PDO;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Request;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\Routing\Exception\MethodNotAllowedException;
use Symfony\Component\Routing\Exception\ResourceNotFoundException;
use Symfony\Component\Routing\Matcher\UrlMatcher;
use Symfony\Component\Routing\RequestContext;
use Symfony\Component\Routing\Route;
use Symfony\Component\Routing\RouteCollection;

final class App
{
    public function __construct(private readonly PDO $db)
    {
    }

    public function handle(Request $request): Response
    {
        $routes = new RouteCollection();
        foreach ([
            ['health', 'GET', '/health'],
            ['state', 'GET', '/api/state'],
            ['reset', 'POST', '/api/reset'],
            ['move', 'POST', '/api/items/{id}/move'],
            ['agree', 'POST', '/api/items/{id}/agree'],
            ['cycle', 'POST', '/api/cycle'],
            ['accept', 'POST', '/api/accept'],
            ['check', 'POST', '/api/release/check'],
            ['fix', 'POST', '/api/release/fix'],
            ['decide', 'POST', '/api/release/decide'],
        ] as [$name, $method, $path]) {
            $routes->add($name, new Route($path, requirements: ['id' => '\d{1,6}'], methods: [$method]));
        }
        try {
            $match = (new UrlMatcher($routes, (new RequestContext())->fromRequest($request)))->match($request->getPathInfo());
        } catch (ResourceNotFoundException | MethodNotAllowedException) {
            return new JsonResponse(['error' => 'Not found'], 404);
        }
        if ($match['_route'] === 'health') {
            $this->db->query('SELECT 1 FROM cycle');

            return new JsonResponse(['ok' => true]);
        }
        $body = json_decode($request->getContent() ?: '{}', true);
        $body = is_array($body) ? $body : [];
        $text = fn (string $key) => is_string($body[$key] ?? null) ? mb_substr(trim($body[$key]), 0, 200) : '';
        $id = (int) ($match['id'] ?? 0);

        $error = match ($match['_route']) {
            'reset' => Seed::run($this->db),
            'move' => $this->move($id, $text('direction') === 'up' ? -1 : 1),
            'agree' => $this->run('UPDATE items SET agreed = true WHERE id = ?', [$id]),
            'cycle' => $this->setCycle($body),
            'accept' => $this->accept($text('signed_by')),
            'check' => $this->run('UPDATE release_state SET checked_version = version, rollback = ?, oncall = ?', [$text('rollback'), $text('oncall')]),
            'fix' => $this->run("UPDATE release_state SET version = 'fixed'"),
            'decide' => $this->decide($text('decision'), $text('rollback'), $text('oncall')),
            default => null,
        };
        if (is_string($error)) {
            return new JsonResponse(['error' => $error] + $this->state(), 422);
        }

        return new JsonResponse($this->state());
    }

    /** @param list<mixed> $params */
    private function run(string $sql, array $params = []): null
    {
        $this->db->prepare($sql)->execute($params);

        return null;
    }

    /** @return list<array<string,mixed>> */
    private function rows(string $sql): array
    {
        return $this->db->query($sql)->fetchAll();
    }

    /** @return array<string,mixed> */
    private function plan(): array
    {
        return Plan::build($this->rows('SELECT * FROM items ORDER BY position'), $this->rows('SELECT * FROM cycle')[0]);
    }

    private function move(int $id, int $step): null
    {
        $ids = array_column($this->rows('SELECT id FROM items ORDER BY position'), 'id');
        $from = array_search($id, $ids, true);
        if ($from !== false && isset($ids[$from + $step])) {
            [$ids[$from], $ids[$from + $step]] = [$ids[$from + $step], $ids[$from]];
            foreach ($ids as $position => $itemId) {
                $this->run('UPDATE items SET position = ? WHERE id = ?', [$position + 1, $itemId]);
            }
        }

        return null;
    }

    /** @param array<string,mixed> $body */
    private function setCycle(array $body): ?string
    {
        foreach (['toil', 'incidents'] as $key) {
            $value = filter_var($body[$key] ?? null, FILTER_VALIDATE_INT, ['options' => ['min_range' => 0, 'max_range' => 100]]);
            if ($value === false) {
                return 'Days must be whole numbers from 0 to 100.';
            }
            $this->run("UPDATE cycle SET {$key} = ?", [$value]);
        }

        return null;
    }

    private function accept(string $name): ?string
    {
        if ($name === '') {
            return 'Type the name of the person accepting the plan.';
        }

        return $this->run('INSERT INTO acceptances (signed_by, fingerprint) VALUES (?, ?)', [$name, $this->plan()['fingerprint']]);
    }

    private function decide(string $decision, string $rollback, string $oncall): ?string
    {
        if (!in_array($decision, ['go', 'no-go'], true)) {
            return 'Decision must be go or no-go.';
        }
        $this->run('UPDATE release_state SET rollback = ?, oncall = ?', [$rollback, $oncall]);
        $view = Release::view($this->rows('SELECT * FROM release_state')[0]);
        if ($decision === 'go' && $view['blockers']) {
            return 'Go refused: ' . implode(' ', $view['blockers']);
        }
        $detail = $decision === 'go'
            ? count($view['checks']) . " checks passed. Rollback: {$rollback}. On call: {$oncall}."
            : (implode(' ', $view['blockers']) ?: 'Held by the manager.');

        return $this->run('INSERT INTO release_log (decision, detail) VALUES (?, ?)', [$decision, $detail]);
    }

    /** @return array<string,mixed> */
    private function state(): array
    {
        $plan = $this->plan();
        $last = $this->rows('SELECT signed_by, fingerprint FROM acceptances ORDER BY id DESC LIMIT 1')[0] ?? null;
        $plan['accepted'] = $last ? ['signed_by' => $last['signed_by'], 'current' => $last['fingerprint'] === $plan['fingerprint']] : null;

        return [
            'plan' => $plan,
            'release' => Release::view($this->rows('SELECT * FROM release_state')[0]) + ['log' => $this->rows('SELECT decision, detail FROM release_log ORDER BY id DESC LIMIT 5')],
            'delivery' => Delivery::summary($this->rows('SELECT * FROM deploys ORDER BY id')) + ['months' => $this->rows('SELECT label, planned, delivered FROM months ORDER BY position')],
        ];
    }
}
