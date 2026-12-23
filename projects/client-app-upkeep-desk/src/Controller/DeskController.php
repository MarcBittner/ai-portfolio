<?php

namespace App\Controller;

use App\Service\Desk;
use App\Service\Refused;
use App\Service\SampleData;
use Symfony\Bundle\FrameworkBundle\Controller\AbstractController;
use Symfony\Component\HttpFoundation\Request;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\Routing\Attribute\Route;

class DeskController extends AbstractController
{
    public function __construct(private readonly Desk $desk)
    {
    }

    #[Route('/', methods: ['GET'])]
    public function index(): Response
    {
        return $this->render('index.html.twig', $this->desk->board());
    }

    #[Route('/health', methods: ['GET'])]
    public function health(): Response
    {
        $this->desk->app('client-intake');

        return $this->json(['status' => 'ok']);
    }

    #[Route('/apps/{slug}', methods: ['GET'])]
    public function docs(string $slug): Response
    {
        $app = $this->desk->app($slug) ?? throw $this->createNotFoundException();

        return $this->render('docs.html.twig', ['app' => $app]);
    }

    #[Route('/requests', methods: ['POST'])]
    public function report(Request $request): Response
    {
        return $this->change($request, fn (array $in) => $this->desk->report($in['app'] ?? null, $in['title'] ?? null));
    }

    #[Route('/requests/{id}/advance', methods: ['POST'], requirements: ['id' => '\d{1,9}'])]
    public function advance(int $id, Request $request): Response
    {
        return $this->change($request, fn (array $in) => $this->desk->advance($id, $in));
    }

    #[Route('/requests/{id}/hours', methods: ['POST'], requirements: ['id' => '\d{1,9}'])]
    public function hours(int $id, Request $request): Response
    {
        return $this->change($request, fn (array $in) => $this->desk->logHours($id, $in['hours'] ?? null));
    }

    #[Route('/reset', methods: ['POST'])]
    public function reset(Request $request, SampleData $data): Response
    {
        return $this->change($request, fn () => $data->reset());
    }

    /** Applies a change and answers with the redrawn board. A JSON body is required, which a cross-site form cannot send. */
    private function change(Request $request, \Closure $action): Response
    {
        if ('json' !== $request->getContentTypeFormat()) {
            return $this->json(['error' => 'Send JSON.'], Response::HTTP_UNSUPPORTED_MEDIA_TYPE);
        }
        $input = json_decode($request->getContent(), true);
        try {
            $action(is_array($input) ? $input : []);
        } catch (Refused $refused) {
            return $this->json(['error' => $refused->getMessage()], Response::HTTP_UNPROCESSABLE_ENTITY);
        }

        return $this->render('_board.html.twig', $this->desk->board());
    }
}
