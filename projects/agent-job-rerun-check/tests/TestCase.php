<?php

namespace Tests;

use App\Review\Facts;
use App\Review\Review;
use Illuminate\Foundation\Testing\TestCase as Base;

abstract class TestCase extends Base
{
    protected function facts(array $change = []): Facts
    {
        return Facts::from($change + Facts::defaults());
    }

    protected function sample(string $name): string
    {
        return file_get_contents(base_path("samples/$name.php"));
    }

    protected function review(string $code, array $facts = []): array
    {
        return Review::of($code, $this->facts($facts));
    }

    /** A job class around the given body of handle(). */
    protected function job(string $body, string $members = ''): string
    {
        return "<?php\nclass J implements ShouldQueue {\n $members\n public function handle(): void {\n$body\n}\n}";
    }

    /** @return array<string, array<int>> scenario name => how often each effect happened */
    protected function table(array $job): array
    {
        $out = [];
        foreach ($job['scenarios'] as $s) {
            $out[$s['kind'].':'.$s['after']] = array_values($s['counts']);
        }

        return $out;
    }

    /** @return array<string, string> finding id => severity */
    protected function found(array $job): array
    {
        return array_column($job['findings'], 'severity', 'id');
    }
}
