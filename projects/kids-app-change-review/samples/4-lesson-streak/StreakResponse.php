<?php

namespace Kids\Lessons;

final class StreakResponse
{
    public function toArray(Streak $streak): array
    {
        return ['days' => $streak->days(), 'best' => $streak->best()];
    }
}
