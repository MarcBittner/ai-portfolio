<?php

namespace App\Command;

use App\Service\SampleData;
use Symfony\Component\Console\Attribute\AsCommand;
use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Output\OutputInterface;

#[AsCommand(name: 'app:setup', description: 'Create the schema and load the invented sample data')]
class SetupCommand extends Command
{
    public function __construct(private readonly SampleData $data)
    {
        parent::__construct();
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $this->data->createSchema();
        $this->data->reset();

        return Command::SUCCESS;
    }
}
