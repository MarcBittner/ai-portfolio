<?php
declare(strict_types=1);

namespace Club\Tests;

use Club\QueryReviewer;
use Club\Schema;
use PHPUnit\Framework\TestCase;

final class QueryReviewerTest extends TestCase
{
    public function testOpenSlotsQueryGetsCompositeIndexEqualityThenSort(): void
    {
        $r = (new QueryReviewer())->review(Schema::samples()['open-slots']['sql']);
        self::assertSame('change before launch', $r['verdict']);
        self::assertStringContainsString('(course_id, tee_date, status, tee_time)', $r['suggested_index']['ddl']);
    }

    public function testFunctionOnColumnAndLeadingWildcardAreFlagged(): void
    {
        $q = new QueryReviewer();
        $titles = array_column($q->review(Schema::samples()['member-upcoming']['sql'])['findings'], 'title');
        self::assertContains('Function on a column in WHERE', $titles);
        $titles = array_column($q->review(Schema::samples()['member-search']['sql'])['findings'], 'title');
        self::assertContains('Leading wildcard LIKE', $titles);
        self::assertContains('Deep OFFSET', $titles);
    }

    public function testIndexedPrimaryKeyLookupIsAcceptable(): void
    {
        $r = (new QueryReviewer())->review('SELECT id FROM members WHERE email = \'a@b.c\' LIMIT 1');
        self::assertSame('acceptable', $r['verdict']);
        self::assertNull($r['suggested_index']);
    }

    public function testRejectsNonSelectAndUnknownTable(): void
    {
        $q = new QueryReviewer();
        foreach (['DELETE FROM members', 'SELECT 1 FROM nowhere WHERE a = 1'] as $sql) {
            try {
                $q->review($sql);
                self::fail('expected rejection');
            } catch (\InvalidArgumentException) {
                self::assertTrue(true);
            }
        }
    }
}
