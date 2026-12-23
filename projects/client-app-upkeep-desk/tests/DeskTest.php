<?php

namespace App\Tests;

use App\Entity\WorkItem;
use App\Service\SampleData;
use Symfony\Bundle\FrameworkBundle\KernelBrowser;
use Symfony\Bundle\FrameworkBundle\Test\WebTestCase;

class DeskTest extends WebTestCase
{
    private KernelBrowser $client;

    protected function setUp(): void
    {
        $this->client = static::createClient();
        $this->client->disableReboot();
        $data = static::getContainer()->get(SampleData::class);
        $data->createSchema();
        $data->reset();
    }

    public function testBoardShowsTheSampleWork(): void
    {
        $this->client->request('GET', '/');

        self::assertResponseIsSuccessful();
        self::assertStringContainsString('Contractor hours this week: 8.5 of 25', $this->content());
        self::assertStringContainsString('Large uploads are lost without a message', $this->content());
    }

    public function testFailingTestsHoldAChangeInTest(): void
    {
        $this->post('/requests/3/advance', ['passed' => '14', 'failed' => '1']);
        self::assertResponseStatusCodeSame(422);
        self::assertStringContainsString('1 test failed', $this->content());

        $this->post('/requests/3/advance', ['passed' => '15', 'failed' => '0']);
        self::assertResponseIsSuccessful();
        self::assertStringContainsString('15 passed', $this->content());
    }

    public function testReleaseNeedsATerseDocumentationLine(): void
    {
        $this->post('/requests/4/advance', ['docLine' => '  ']);
        self::assertResponseStatusCodeSame(422);
        $this->post('/requests/4/advance', ['docLine' => str_repeat('x', WorkItem::DOC_LINE_MAX + 1)]);
        self::assertResponseStatusCodeSame(422);

        $this->post('/requests/4/advance', ['docLine' => 'Invoices now include the last day of the month.']);
        self::assertResponseIsSuccessful();
        $this->client->request('GET', '/apps/time-and-billing');
        self::assertStringContainsString('Invoices now include the last day of the month.', $this->content());

        $this->post('/requests/4/advance', ['docLine' => 'Again.']);
        self::assertResponseStatusCodeSame(422);
    }

    public function testEveryStageAsksForItsProof(): void
    {
        $this->post('/requests/1/advance', ['acceptance' => 'short']);
        self::assertResponseStatusCodeSame(422);
        $this->post('/requests/1/advance', ['acceptance' => 'A client can download the scorecard as a PDF.']);
        self::assertResponseIsSuccessful();
        $this->post('/requests/1/advance', ['branch' => 'main']);
        self::assertResponseStatusCodeSame(422);
        $this->post('/requests/1/advance', ['branch' => 'feature/score-pdf']);
        self::assertResponseIsSuccessful();
        $this->post('/requests/1/advance', ['passed' => '0', 'failed' => '0']);
        self::assertResponseStatusCodeSame(422);
    }

    public function testHoursStopAtTheWeeklyLimit(): void
    {
        $this->post('/requests/1/hours', ['hours' => '20']);
        self::assertResponseStatusCodeSame(422);
        self::assertStringContainsString('Only 16.5 of the 25', $this->content());

        $this->post('/requests/1/hours', ['hours' => '16.5']);
        self::assertResponseIsSuccessful();
        self::assertStringContainsString('25 of 25', $this->content());

        $this->post('/requests/1/hours', ['hours' => '0.1']);
        self::assertResponseStatusCodeSame(422);
    }

    public function testRequestsAreAddedAndEscaped(): void
    {
        $this->post('/requests', ['app' => 'client-intake', 'title' => '<b>Login link expires early</b>']);

        self::assertResponseIsSuccessful();
        self::assertStringContainsString('&lt;b&gt;Login link', $this->content());

        $this->post('/requests', ['app' => 'nope', 'title' => 'Something long enough']);
        self::assertResponseStatusCodeSame(422);
    }

    public function testPlainFormPostsAreRejected(): void
    {
        $this->client->request('POST', '/reset');

        self::assertResponseStatusCodeSame(415);
    }

    /** @param array<string, string> $body */
    private function post(string $url, array $body): void
    {
        $this->client->jsonRequest('POST', $url, $body);
    }

    private function content(): string
    {
        return (string) $this->client->getResponse()->getContent();
    }
}
