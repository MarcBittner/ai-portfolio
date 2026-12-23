<?php

namespace App\Service;

use App\Entity\ClientApp;
use App\Entity\Stage;
use App\Entity\WorkItem;
use Doctrine\DBAL\LockMode;
use Doctrine\ORM\EntityManagerInterface;

class Desk
{
    public const WEEK_HOURS = 25;
    private const MAX_ITEMS = 60;

    public function __construct(private readonly EntityManagerInterface $em)
    {
    }

    /** @return array{apps: ClientApp[], columns: list<array{stage: Stage, items: WorkItem[]}>, hours: float, weekHours: int} */
    public function board(): array
    {
        $items = $this->em->getRepository(WorkItem::class)->findBy([], ['id' => 'ASC']);

        return [
            'apps' => $this->em->getRepository(ClientApp::class)->findBy([], ['id' => 'ASC']),
            'columns' => array_map(static fn (Stage $stage): array => [
                'stage' => $stage,
                'items' => array_values(array_filter($items, static fn (WorkItem $i): bool => $i->getStage() === $stage)),
            ], Stage::cases()),
            'hours' => $this->hoursUsed($items),
            'weekHours' => self::WEEK_HOURS,
        ];
    }

    /** @param array<string, mixed> $input */
    public function advance(int $id, array $input): void
    {
        $this->em->wrapInTransaction(function () use ($id, $input): void {
            $this->item($id)->advance($input, date('Y-m-d'));
        });
    }

    public function logHours(int $id, mixed $hours): void
    {
        $hours = filter_var($hours, FILTER_VALIDATE_FLOAT);
        if (false === $hours || $hours < 0.25 || $hours > self::WEEK_HOURS || floor($hours * 4) !== $hours * 4) {
            throw new Refused('Log hours in quarter hours, from 0.25 upward.');
        }

        $this->em->wrapInTransaction(function () use ($id, $hours): void {
            // Serialises writers so two requests cannot both pass the weekly limit.
            $this->em->getConnection()->executeStatement('SELECT pg_advisory_xact_lock(1)');
            $used = $this->hoursUsed($this->em->getRepository(WorkItem::class)->findAll());
            if ($used + $hours > self::WEEK_HOURS) {
                throw new Refused(sprintf('Only %g of the %d contracted hours are left this week.', self::WEEK_HOURS - $used, self::WEEK_HOURS));
            }
            $this->item($id)->logHours($hours);
        });
    }

    public function report(mixed $slug, mixed $title): void
    {
        $title = is_string($title) ? trim($title) : '';
        if (mb_strlen($title) < 8 || mb_strlen($title) > 80) {
            throw new Refused('Describe the request in 8 to 80 characters.');
        }
        $app = is_string($slug) ? $this->app($slug) : null;
        if (null === $app) {
            throw new Refused('Pick one of the applications.');
        }
        if ($this->em->getRepository(WorkItem::class)->count([]) >= self::MAX_ITEMS) {
            throw new Refused('The sample board is full. Press Reset sample data.');
        }
        $this->em->persist(new WorkItem($app, $title));
        $this->em->flush();
    }

    public function app(string $slug): ?ClientApp
    {
        return $this->em->getRepository(ClientApp::class)->findOneBy(['slug' => $slug]);
    }

    private function item(int $id): WorkItem
    {
        return $this->em->find(WorkItem::class, $id, LockMode::PESSIMISTIC_WRITE)
            ?? throw new Refused('That request no longer exists. Reload the page.');
    }

    /** @param WorkItem[] $items */
    private function hoursUsed(array $items): float
    {
        return array_sum(array_map(static fn (WorkItem $i): float => $i->getHours(), $items));
    }
}
