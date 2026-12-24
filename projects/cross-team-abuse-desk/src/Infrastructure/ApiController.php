<?php

declare(strict_types=1);

namespace Abuse\Infrastructure;

use Abuse\Domain\Replay;
use Abuse\Domain\Response;
use Abuse\Domain\RiskRegister;
use Abuse\Domain\Scenario;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Request;
use Symfony\Component\HttpFoundation\Response as HttpResponse;

final class ApiController
{
    public function __construct(
        private readonly Scenario $scenario,
        private readonly Response $response,
        private readonly Replay $replay,
        private readonly RiskRegister $register,
        private readonly Store $store,
        private readonly string $publicDir,
    ) {}

    public function health(): JsonResponse
    {
        return new JsonResponse(['ok' => true]);
    }

    public function page(): HttpResponse
    {
        $html = @file_get_contents($this->publicDir.'/index.html');

        return false === $html ? new HttpResponse('Web build missing', 503) : new HttpResponse($html);
    }

    public function state(): JsonResponse
    {
        $rows = $this->store->all();
        $current = [];
        foreach ($rows as $row) {
            $current[$row['campaign']][$row['kind']] = $row['value'];
        }
        $campaigns = [];
        foreach ($this->scenario->campaigns() as $id => $c) {
            $options = [];
            foreach (Response::OPTIONS as $key => $label) {
                $options[] = ['key' => $key, 'label' => $label] + $this->response->outcome($key, $c['accounts']);
            }
            $chosen = $current[$id]['response'] ?? null;
            $outcome = null === $chosen ? null : ['option' => $chosen] + $this->response->outcome($chosen, $c['accounts']);
            $closed = isset($current[$id]['fix']) ? (int) $current[$id]['fix'] : null;
            $campaigns[] = [
                'id' => $id, 'title' => $c['title'], 'summary' => $c['summary'], 'owner' => $c['owner'], 'dueDays' => $c['dueDays'],
                'control' => $c['control'], 'accounts' => $c['accounts'], 'options' => $options,
                'chosen' => $chosen, 'closedLimit' => $closed,
                'risk' => $this->register->entry($c, $outcome, $closed),
            ];
        }

        return new JsonResponse(['teams' => Scenario::TEAMS, 'campaigns' => $campaigns, 'decisions' => array_reverse($rows)]);
    }

    public function respond(Request $request, string $id): JsonResponse
    {
        $campaign = $this->scenario->campaigns()[$id] ?? null;
        if (null === $campaign) {
            return $this->refuse('No such campaign.', 404);
        }
        $option = $this->field($request, 'option');
        $reason = trim($this->field($request, 'reason'));
        if (!isset(Response::OPTIONS[$option])) {
            return $this->refuse('Pick one of the three responses.', 422);
        }
        if ('' === $reason || mb_strlen($reason) > 300) {
            return $this->refuse('Give a reason of 1 to 300 characters, so the next reviewer knows why.', 422);
        }
        $this->store->add($id, 'response', $option, $reason);

        return new JsonResponse(['ok' => true]);
    }

    public function replay(Request $request, string $id): JsonResponse
    {
        $campaign = $this->scenario->campaigns()[$id] ?? null;
        $limit = (int) $request->query->get('limit', '0');
        if (null === $campaign || $limit < 1 || $limit > $campaign['control']['max']) {
            return $this->refuse('No such campaign or limit.', 422);
        }

        return new JsonResponse($this->replay->run($campaign['events'], $limit));
    }

    public function close(Request $request, string $id): JsonResponse
    {
        $campaign = $this->scenario->campaigns()[$id] ?? null;
        $limit = (int) $this->field($request, 'limit');
        if (null === $campaign || $limit < 1 || $limit > $campaign['control']['max']) {
            return $this->refuse('No such campaign or limit.', 422);
        }
        $result = $this->replay->run($campaign['events'], $limit);
        if (!$result['passes']) {
            return $this->refuse(\sprintf('Not closed. The fix must block at least %d%% of the recorded attack and no genuine use; this limit blocks %d%% and %d genuine.', Replay::MIN_BLOCKED_PERCENT, $result['percent'], $result['genuineBlocked']), 409);
        }
        $this->store->add($id, 'fix', (string) $limit, 'Replay blocked '.$result['percent'].'% of the attack and no genuine use.');

        return new JsonResponse(['ok' => true]);
    }

    public function reset(): JsonResponse
    {
        $this->store->reset();

        return new JsonResponse(['ok' => true]);
    }

    private function field(Request $request, string $name): string
    {
        $body = json_decode($request->getContent(), true);
        $value = \is_array($body) ? ($body[$name] ?? '') : '';

        return \is_scalar($value) ? (string) $value : '';
    }

    private function refuse(string $message, int $status): JsonResponse
    {
        return new JsonResponse(['error' => $message], $status);
    }
}
