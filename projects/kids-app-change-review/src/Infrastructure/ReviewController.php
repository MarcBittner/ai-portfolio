<?php

declare(strict_types=1);

namespace Review\Infrastructure;

use Review\Application\ReviewChange;
use Review\Domain\Change;
use Review\Domain\ChangedFile;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Request;
use Symfony\Component\HttpFoundation\Response;

final class ReviewController
{
    private const MAX_BYTES = 60_000;

    public function __construct(private readonly ReviewChange $review, private readonly SampleChanges $samples, private readonly string $webDist) {}

    public function health(): JsonResponse
    {
        return new JsonResponse(['ok' => true]);
    }

    public function changes(): JsonResponse
    {
        return new JsonResponse($this->samples->all());
    }

    public function review(Request $request): JsonResponse
    {
        $body = $request->getContent();
        $data = \strlen($body) <= self::MAX_BYTES ? json_decode($body, true, 8) : null;
        if (!\is_array($data) || !\is_array($data['files'] ?? null) || \count($data['files']) > 12) {
            return new JsonResponse(['error' => 'Send JSON with up to 12 files, 60 KB in total.'], 400);
        }
        $files = [];
        foreach ($data['files'] as $f) {
            if (!\is_array($f) || !\is_string($f['path'] ?? null) || !\is_string($f['content'] ?? null)) {
                return new JsonResponse(['error' => 'Each file needs a path and content.'], 400);
            }
            $files[] = new ChangedFile($f['path'], $f['content']);
        }
        $text = static fn (string $k): string => \is_string($data[$k] ?? null) ? trim($data[$k]) : '';

        return new JsonResponse(($this->review)(new Change($text('author'), $text('specLink'), $text('reviewer'), $files)));
    }

    public function page(): Response
    {
        $index = $this->webDist.'/index.html';

        return is_file($index) ? new Response((string) file_get_contents($index)) : new Response('Web build missing.', 500);
    }
}
