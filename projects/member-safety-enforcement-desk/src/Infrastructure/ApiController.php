<?php

declare(strict_types=1);

namespace Safety\Infrastructure;

use Safety\Application\Desk;
use Safety\Domain\Classifier;
use Safety\Domain\Threshold;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Request;
use Symfony\Component\HttpFoundation\Response;

final class ApiController
{
    public function __construct(
        private readonly Desk $desk,
        private readonly Seed $seed,
        private readonly Notice $notice,
        private readonly Threshold $threshold,
        private readonly Store $store,
        private readonly string $webDist,
    ) {}

    public function health(): JsonResponse
    {
        $this->seed->ensure();

        return new JsonResponse(['ok' => true]);
    }

    public function overview(): JsonResponse
    {
        $this->seed->ensure();

        return new JsonResponse($this->desk->overview());
    }

    public function showCase(int $id): JsonResponse
    {
        $this->seed->ensure();

        return $this->found($this->desk->case($id));
    }

    public function member(int $id): JsonResponse
    {
        $this->seed->ensure();

        return $this->found($this->desk->member($id));
    }

    public function decide(Request $request, int $id): JsonResponse
    {
        $this->seed->ensure();
        [$status, $error] = $this->desk->decide($id, $this->field($request, 'action'), $this->field($request, 'role'), $this->field($request, 'note'));

        return $this->result($status, $error, fn () => $this->desk->case($id));
    }

    public function reverse(Request $request, int $id): JsonResponse
    {
        $this->seed->ensure();
        [$status, $error] = $this->desk->reverse($id, $this->field($request, 'role'), $this->field($request, 'note'));

        return $this->result($status, $error, fn () => ['ok' => true]);
    }

    public function age(Request $request, int $id): JsonResponse
    {
        $this->seed->ensure();
        [$status, $error] = $this->desk->checkAge($id, $this->field($request, 'result'));

        return $this->result($status, $error, fn () => $this->desk->member($id));
    }

    public function deletion(int $id): JsonResponse
    {
        $this->seed->ensure();
        [$status, $error] = $this->desk->requestDeletion($id);

        return $this->result($status, $error, fn () => $this->desk->member($id));
    }

    public function notice(int $id): JsonResponse
    {
        $this->seed->ensure();
        $case = $this->desk->case($id);
        $c = $this->store->one('SELECT outcome, category, member_id FROM cases WHERE id = ?', [$id]);
        if (null === $case || null === $c || null === $c['outcome']) {
            return new JsonResponse(['error' => 'Decide the case first: the notice states the decision.'], 409);
        }
        $others = array_column($this->store->all('SELECT handle FROM members WHERE id <> ?', [$c['member_id']]), 'handle');

        return new JsonResponse($this->notice->draft($c['outcome'], $c['category'], $others));
    }

    public function replay(Request $request): JsonResponse
    {
        $category = (string) $request->query->get('category', 'harassment');
        $value = filter_var($request->query->get('value', '0.5'), \FILTER_VALIDATE_FLOAT);
        if (!isset(Classifier::CATEGORIES[$category]) || 'fair_play' === $category || false === $value || $value < 0 || $value > 1) {
            return new JsonResponse(['error' => 'Choose a category and a threshold between 0 and 1.'], 422);
        }

        return new JsonResponse($this->threshold->replay($category, $value));
    }

    public function audit(): JsonResponse
    {
        $this->seed->ensure();

        return new JsonResponse($this->desk->audit());
    }

    public function reset(): JsonResponse
    {
        $this->seed->ensure(true);

        return new JsonResponse(['ok' => true]);
    }

    public function page(): Response
    {
        $index = $this->webDist.'/index.html';

        return is_file($index) ? new Response((string) file_get_contents($index)) : new Response('Web build missing.', 500);
    }

    private function field(Request $request, string $name): string
    {
        $data = json_decode(substr($request->getContent(), 0, 4000), true, 4);
        $value = \is_array($data) ? ($data[$name] ?? '') : '';

        return \is_string($value) ? mb_substr(trim($value), 0, 300) : '';
    }

    private function found(?array $data): JsonResponse
    {
        return null === $data ? new JsonResponse(['error' => 'Not found.'], 404) : new JsonResponse($data);
    }

    private function result(int $status, ?string $error, callable $ok): JsonResponse
    {
        return 200 === $status ? new JsonResponse($ok()) : new JsonResponse(['error' => $error], $status);
    }
}
