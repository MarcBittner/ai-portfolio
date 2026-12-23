<?php

namespace Kids\Puzzles;

final class ProgressResponse
{
    public function toArray(Progress $progress): array
    {
        return [
            'puzzle_rating' => $progress->rating(),
            'rating' => $progress->rating(), // remove once every app reads puzzle_rating
            'solved' => $progress->solved(),
        ];
    }
}
