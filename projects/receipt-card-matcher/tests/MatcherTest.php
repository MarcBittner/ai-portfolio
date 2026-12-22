<?php

declare(strict_types=1);

namespace Matcher\Tests;

use Matcher\Api;
use Matcher\Books;
use Matcher\Model;
use Matcher\Reader;
use Matcher\Sample;
use Matcher\Store;
use PDO;
use PHPUnit\Framework\TestCase;

final class MatcherTest extends TestCase
{
    private Store $store;

    protected function setUp(): void
    {
        $this->store = new Store(new PDO('sqlite::memory:'));
        $this->store->reset();
    }

    private function statusOf(int $id): string
    {
        return $this->store->receipt($id)['status'];
    }

    public function testSampleSplitsIntoMatchedAndReviewWithReasons(): void
    {
        foreach ([1, 2, 3, 5] as $id) {
            self::assertSame('matched', $this->statusOf($id), "R$id");
        }
        $reasons = [4 => 'tip', 6 => 'exchange rate', 7 => '2 card charges', 8 => 'second copy of receipt R1', 9 => 'No card charge'];
        foreach ($reasons as $id => $why) {
            self::assertSame('review', $this->statusOf($id), "R$id");
            self::assertStringContainsString($why, $this->store->receipt($id)['reason']);
        }
    }

    public function testReimportAddsNothing(): void
    {
        self::assertSame(['added' => 0, 'already' => 10], $this->store->import(Sample::FEED));
    }

    public function testBadRowImportsNothing(): void
    {
        try {
            $this->store->import("txn_id,date,merchant,amount,currency,cardholder\nTX-9,2026-03-01,A,1.00,USD,x\nTX-10,2026-02-30,B,1.00,USD,x");
            self::fail('expected a rejected import');
        } catch (\InvalidArgumentException) {
            self::assertCount(10, $this->store->state()['charges']);
        }
    }

    public function testWrongModelTotalIsNeverApplied(): void
    {
        $reading = ['merchant' => 'Bluefern Cafe', 'date' => '2026-03-02', 'total' => 1320, 'currency' => 'USD'];
        self::assertStringContainsString('18.40', $this->store->applyReading(1, $reading)[0]);
        self::assertSame(1840, $this->store->receipt(1)['total']);
        self::assertSame('matched', $this->statusOf(1));
    }

    public function testInventedMerchantAndDateAreRejected(): void
    {
        $problems = Reader::problems(Sample::RECEIPTS[0], ['merchant' => 'Harbor Grill', 'date' => '2026-03-09', 'total' => 1840]);
        self::assertCount(2, $problems);
    }

    public function testModelReplyParsing(): void
    {
        $f = Model::parse("```json\n{\"merchant\":\"A\",\"date\":\"2026-03-02\",\"total\":\"1,204.5\",\"currency\":\"XXX\"}\n```");
        self::assertSame(120450, $f['total']);
        self::assertSame('USD', $f['currency']);
        self::assertNull(Model::parse('I cannot read this.'));
    }

    public function testAttachNeedsAReasonAndAnOpenCharge(): void
    {
        $api = new Api($this->store, new Model(''));
        self::assertSame(422, $api->handle('POST', '/api/receipts/4/attach', ['charge_id' => 'TX-1004', 'note' => ' '])[0]);
        self::assertSame(422, $api->handle('POST', '/api/receipts/4/attach', ['charge_id' => 'TX-1001', 'note' => 'x'])[0]);
        self::assertSame(200, $api->handle('POST', '/api/receipts/4/attach', ['charge_id' => 'TX-1004', 'note' => '20% tip on the slip'])[0]);
        self::assertSame('approved', $this->statusOf(4));
    }

    public function testAiRereadKeepsYourApproval(): void
    {
        $this->store->attach(4, 'TX-1004', '20% tip');
        $this->store->applyReading(4, Reader::byRules(Sample::RECEIPTS[3]));
        self::assertSame('approved', $this->statusOf(4));
        self::assertSame('20% tip', $this->store->receipt(4)['note']);
    }

    public function testExportIsBalancedSentOnceAndLocks(): void
    {
        $first = $this->store->export();
        self::assertSame(4, $first['count']);
        self::assertSame(9, substr_count($first['csv'], "\n"));
        self::assertSame(0, $this->store->export()['count']);
        $this->expectException(\InvalidArgumentException::class);
        $this->store->reject(1, 'too late');
    }

    public function testFormulaCellsAreNeutralised(): void
    {
        self::assertSame("'=1+1", Books::cell('=1+1'));
    }

    public function testNoModelKeepsTheReading(): void
    {
        [$status, $body] = (new Api($this->store, new Model('')))->handle('POST', '/api/receipts/1/read-ai', []);
        self::assertSame(200, $status);
        self::assertFalse($body['accepted']);
    }
}
