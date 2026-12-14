<?php
declare(strict_types=1);

namespace Club;

use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Request;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\Routing\Exception\ResourceNotFoundException;
use Symfony\Component\Routing\Matcher\UrlMatcher;
use Symfony\Component\Routing\RequestContext;
use Symfony\Component\Routing\Route;
use Symfony\Component\Routing\RouteCollection;

final class App
{
    private RouteCollection $routes;

    public function __construct(
        private readonly CostEstimator $cost = new CostEstimator(),
        private readonly QueryReviewer $reviewer = new QueryReviewer(),
        private readonly AdrWriter $adr = new AdrWriter(),
    ) {
        $this->routes = new RouteCollection();
        $this->routes->add('home', new Route('/', methods: ['GET']));
        $this->routes->add('health', new Route('/health', methods: ['GET']));
        $this->routes->add('scenarios', new Route('/api/scenarios', methods: ['GET']));
        $this->routes->add('estimate', new Route('/api/estimate', methods: ['GET']));
        $this->routes->add('review', new Route('/api/query-review', methods: ['POST']));
        $this->routes->add('adr', new Route('/api/adr', methods: ['GET']));
    }

    public function handle(Request $request): Response
    {
        $matcher = new UrlMatcher($this->routes, (new RequestContext())->fromRequest($request));
        try {
            $match = $matcher->match($request->getPathInfo());
        } catch (ResourceNotFoundException) {
            return new JsonResponse(['error' => 'not found'], 404);
        } catch (\Throwable) {
            return new JsonResponse(['error' => 'method not allowed'], 405);
        }

        try {
            return match ($match['_route']) {
                'home' => new Response(Page::html(), 200, ['Content-Type' => 'text/html; charset=utf-8']),
                'health' => new JsonResponse(['status' => 'ok', 'php' => PHP_VERSION]),
                'scenarios' => new JsonResponse([
                    'scenarios' => array_map(static fn (array $s): array => ['title' => $s['title'], 'story' => $s['story']], Scenarios::all()),
                    'samples' => Schema::samples(),
                    'tables' => Schema::tables(),
                ]),
                'estimate' => new JsonResponse($this->cost->compare(
                    (string) $request->query->get('scenario', 'tee-time-release'),
                    $request->query->getBoolean('cache'),
                    $request->query->getBoolean('savings_plan'),
                )),
                'review' => new JsonResponse($this->reviewer->review($this->sqlFrom($request))),
                'adr' => new JsonResponse(['markdown' => $this->adrFor($request)]),
            };
        } catch (\InvalidArgumentException $e) {
            return new JsonResponse(['error' => $e->getMessage()], 400);
        }
    }

    private function sqlFrom(Request $request): string
    {
        $body = json_decode($request->getContent(), true);
        $sql = is_array($body) ? ($body['sql'] ?? '') : '';
        if (!is_string($sql) || trim($sql) === '' || strlen($sql) > 2000) {
            throw new \InvalidArgumentException('send JSON {"sql": "SELECT ..."} up to 2000 characters');
        }
        return $sql;
    }

    private function adrFor(Request $request): string
    {
        $cmp = $this->cost->compare(
            (string) $request->query->get('scenario', 'tee-time-release'),
            $request->query->getBoolean('cache'),
            $request->query->getBoolean('savings_plan'),
        );
        $reviews = array_map(
            fn (array $s): array => $this->reviewer->review($s['sql']),
            array_values(Schema::samples()),
        );
        return $this->adr->write($cmp, $reviews);
    }
}
