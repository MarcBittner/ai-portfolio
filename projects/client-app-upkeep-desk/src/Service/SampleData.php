<?php

namespace App\Service;

use App\Entity\ClientApp;
use App\Entity\WorkItem;
use Doctrine\ORM\EntityManagerInterface;
use Doctrine\ORM\Tools\SchemaTool;

class SampleData
{
    public function __construct(private readonly EntityManagerInterface $em)
    {
    }

    public function createSchema(): void
    {
        $tool = new SchemaTool($this->em);
        $classes = $this->em->getMetadataFactory()->getAllMetadata();
        $tool->dropSchema($classes);
        $tool->createSchema($classes);
    }

    public function reset(): void
    {
        $this->em->wrapInTransaction(function (): void {
            $this->em->getConnection()->executeStatement('TRUNCATE work_item, client_app RESTART IDENTITY');
            $this->em->clear();
            $this->seed();
        });
    }

    private function seed(): void
    {
        $intake = new ClientApp('client-intake', 'Client intake portal', 'Clients', 'Clients describe a new business idea and upload supporting files.', 'Symfony, PostgreSQL, jQuery');
        $score = new ClientApp('idea-scorecard', 'Idea scorecard', 'Firm and clients', 'Advisers score each idea; the client reads the result.', 'Symfony, MariaDB, React');
        $time = new ClientApp('time-and-billing', 'Time and billing', 'Firm', 'Staff record hours and produce monthly invoices.', 'Symfony, PostgreSQL');
        $intake->addChange('2026-12-04', 'Clients can save a half-finished idea and return to it.');
        $time->addChange('2026-12-11', 'Invoices round each line to whole cents before adding up.');

        foreach ([$intake, $score, $time] as $app) {
            $this->em->persist($app);
        }

        $today = date('Y-m-d');
        $branch = ['branch' => 'fix/upload-limit'];
        $rows = [
            [$score, 'Export the scorecard as a PDF for clients', [], 0],
            [$intake, 'Email the adviser when an idea arrives', [['acceptance' => 'The adviser gets one email with a link to the new idea.']], 1.5],
            [$intake, 'Large uploads are lost without a message', [['acceptance' => 'A file over 10 MB is refused with a clear message.'], $branch], 4],
            [$time, 'Monthly invoice skips entries from the last day', [['acceptance' => 'Entries dated on the last day appear on that month.'], ['branch' => 'fix/invoice-month-end'], ['passed' => 22, 'failed' => 0]], 3],
            [$score, 'Score page prints over two sheets', [['acceptance' => 'The score page prints on one A4 sheet.'], ['branch' => 'fix/score-print'], ['passed' => 9, 'failed' => 0], ['docLine' => 'The score page prints on one sheet.']], 0],
        ];
        foreach ($rows as [$app, $title, $steps, $hours]) {
            $item = new WorkItem($app, $title);
            foreach ($steps as $step) {
                $item->advance($step, $today);
            }
            if ($hours) {
                $item->logHours($hours);
            }
            $this->em->persist($item);
        }
    }
}
