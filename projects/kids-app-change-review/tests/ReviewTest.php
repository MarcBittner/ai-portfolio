<?php

declare(strict_types=1);

namespace Review\Tests;

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Review\Application\ReviewChange;
use Review\Domain\Change;
use Review\Domain\ChangedFile;
use Review\Domain\Rule\PhpSource;
use Review\Infrastructure\Kernel;
use Review\Infrastructure\SampleChanges;
use Symfony\Component\HttpFoundation\Request;

final class ReviewTest extends TestCase
{
    /** @return iterable<string, array{string, list<string>}> */
    public static function samples(): iterable
    {
        yield 'leaderboard' => ['CH-101', ['Child data on shared screens', 'Review standard for agent work', 'Review standard for agent work']];
        yield 'rename' => ['CH-102', ['Web, iPhone and Android agree with the server', 'Web, iPhone and Android agree with the server']];
        yield 'coach note' => ['CH-103', ['Unfiltered text to a child', 'Classroom access check', 'Review standard for agent work', 'Review standard for agent work']];
        yield 'streak' => ['CH-104', []];
        yield 'analytics' => ['CH-105', ['Third-party tracking in a kids app']];
        yield 'search' => ['CH-106', ['SQL built from input']];
    }

    /** @param list<string> $rules */
    #[DataProvider('samples')]
    public function testSampleIsCaughtAsWrittenAndPassesOnceFixed(string $id, array $rules): void
    {
        $sample = array_values(array_filter((new SampleChanges(__DIR__.'/../samples'))->all(), static fn (array $c) => $c['id'] === $id))[0];
        $written = array_map(static fn (array $f) => new ChangedFile($f['path'], $f['content']), $sample['files']);
        $result = (new ReviewChange())(new Change($sample['author'], $sample['specLink'], $sample['reviewer'], $written));
        self::assertSame($rules, array_map(static fn ($f) => $f->rule, $result['findings']));

        $fixed = array_map(static fn (array $f) => new ChangedFile($f['path'], $f['fixed'] ?? $f['content']), $sample['files']);
        foreach ($sample['fixAdds'] as $f) {
            $fixed[] = new ChangedFile($f['path'], $f['content']);
        }
        $after = (new ReviewChange())(new Change($sample['author'], 'specs/x.md', 'Backend lead', $fixed));
        self::assertSame('ready', $after['verdict']);
    }

    public function testCommentsAndStringsAreNotCode(): void
    {
        $source = new PhpSource("<?php // 'email' => 1\n\$a = \"'email' => 2\"; \$x = 'SELECT id FROM t WHERE a = ?';");

        self::assertSame([], $source->arrayKeys());
        self::assertSame([], $source->sqlBuiltFromVariables());
    }

    public function testApiReviewsAChangeAndRejectsBadInput(): void
    {
        $kernel = new Kernel('test', true);
        $post = static fn (string $body) => $kernel->handle(Request::create('/api/review', 'POST', content: $body));

        $ok = $post((string) json_encode(['author' => 'engineer', 'files' => [['path' => 'ios/A.swift', 'content' => "import Amplitude\n"]]]));
        self::assertSame('blocked', json_decode((string) $ok->getContent(), true)['verdict']);
        self::assertSame(400, $post('nonsense')->getStatusCode());
        self::assertSame(200, $kernel->handle(Request::create('/health'))->getStatusCode());
        $kernel->shutdown();
        restore_exception_handler();
    }
}
