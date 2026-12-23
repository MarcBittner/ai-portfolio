<?php

namespace Kids\Puzzles;

final class ProgressResponse
{
    public function toArray(Progress $progress): array
    {
        return [
            'puzzle_rating' => $progress->rating(),
            'solved' => $progress->solved(),
        ];
    }
}
