<?php
declare(strict_types=1);

namespace Mpi;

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
    private RouteCollection $routes;
    private CallEngine $engine;

    public function __construct(private readonly Db $db = new Db())
    {
        $this->engine = new CallEngine($this->db, new Dms($this->db));
        $this->routes = new RouteCollection();
        $this->routes->add('home', new Route('/', methods: ['GET']));
        $this->routes->add('health', new Route('/health', methods: ['GET']));
        $this->routes->add('inspections', new Route('/api/inspections', methods: ['GET']));
        $this->routes->add('call', new Route('/api/calls', methods: ['POST']));
        $this->routes->add('metrics', new Route('/api/metrics', methods: ['GET']));
    }

    public function handle(Request $request): Response
    {
        $matcher = new UrlMatcher($this->routes, (new RequestContext())->fromRequest($request));
        try {
            $match = $matcher->match($request->getPathInfo());
        } catch (ResourceNotFoundException) {
            return new JsonResponse(['error' => 'not found'], 404);
        } catch (MethodNotAllowedException) {
            return new JsonResponse(['error' => 'method not allowed'], 405);
        }

        try {
            return match ($match['_route']) {
                'home' => new Response(Page::html(), 200, ['Content-Type' => 'text/html; charset=utf-8']),
                'health' => new JsonResponse(['status' => 'ok', 'php' => PHP_VERSION]),
                'inspections' => new JsonResponse(['inspections' => Inspections::all(), 'presets' => Inspections::replyPresets()]),
                'call' => new JsonResponse($this->call($request)),
                'metrics' => new JsonResponse($this->db->metrics()),
            };
        } catch (\InvalidArgumentException $e) {
            return new JsonResponse(['error' => $e->getMessage()], 400);
        }
    }

    private function call(Request $request): array
    {
        $b = json_decode($request->getContent(), true);
        if (!is_array($b) || !is_string($b['ro_id'] ?? null) || !is_array($b['replies'] ?? null)) {
            throw new \InvalidArgumentException('send JSON {"ro_id": "ro-4821", "replies": ["..."]}');
        }
        $replies = array_map(static fn ($r): string => substr((string) (is_scalar($r) ? $r : ''), 0, 300), $b['replies']);
        $hour = isset($b['utc_hour']) ? (int) $b['utc_hour'] : null;
        if ($hour !== null && ($hour < 0 || $hour > 23)) {
            throw new \InvalidArgumentException('utc_hour must be 0-23');
        }
        return $this->engine->run($b['ro_id'], $replies, $hour, (bool) ($b['flaky_dms'] ?? false));
    }
}
