<?php

namespace App\Entity;

use Doctrine\ORM\Mapping as ORM;

#[ORM\Entity]
class ClientApp
{
    #[ORM\Id, ORM\GeneratedValue, ORM\Column]
    private ?int $id = null;

    /** @var list<array{date: string, text: string}> */
    #[ORM\Column(type: 'json')]
    private array $changeLog = [];

    public function __construct(
        #[ORM\Column(unique: true)]
        public readonly string $slug,
        #[ORM\Column]
        public readonly string $name,
        #[ORM\Column]
        public readonly string $usedBy,
        #[ORM\Column]
        public readonly string $purpose,
        #[ORM\Column]
        public readonly string $runsWith,
    ) {
    }

    public function addChange(string $date, string $text): void
    {
        $this->changeLog = [['date' => $date, 'text' => $text], ...$this->changeLog];
    }

    /** @return list<array{date: string, text: string}> */
    public function getChangeLog(): array
    {
        return $this->changeLog;
    }
}
