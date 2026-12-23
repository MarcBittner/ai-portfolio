<?php

namespace App\Entity;

use App\Service\Refused;
use Doctrine\ORM\Mapping as ORM;

#[ORM\Entity]
class WorkItem
{
    public const DOC_LINE_MAX = 140;

    #[ORM\Id, ORM\GeneratedValue, ORM\Column]
    private ?int $id = null;

    #[ORM\Column(enumType: Stage::class)]
    private Stage $stage = Stage::Design;

    #[ORM\Column(nullable: true)]
    private ?string $acceptance = null;

    #[ORM\Column(nullable: true)]
    private ?string $branch = null;

    #[ORM\Column(nullable: true)]
    private ?int $testsPassed = null;

    #[ORM\Column]
    private float $hours = 0;

    public function __construct(
        #[ORM\ManyToOne]
        #[ORM\JoinColumn(nullable: false)]
        public readonly ClientApp $app,
        #[ORM\Column]
        public readonly string $title,
    ) {
    }

    /**
     * Each stage is left only with the evidence that stage owes.
     *
     * @param array<string, mixed> $input
     */
    public function advance(array $input, string $today): void
    {
        $text = static fn (string $key): string => is_string($input[$key] ?? null) ? trim($input[$key]) : '';

        switch ($this->stage) {
            case Stage::Design:
                $check = $text('acceptance');
                if (mb_strlen($check) < 10 || mb_strlen($check) > 200) {
                    throw new Refused('Write the acceptance check in 10 to 200 characters: what the user will be able to do.');
                }
                $this->acceptance = $check;
                break;
            case Stage::Build:
                $branch = $text('branch');
                if (!preg_match('#^(feature|fix)/[a-z0-9][a-z0-9-]{2,60}$#', $branch)) {
                    throw new Refused('Name the Git branch like fix/upload-size or feature/score-export.');
                }
                $this->branch = $branch;
                break;
            case Stage::Test:
                $passed = filter_var($input['passed'] ?? null, FILTER_VALIDATE_INT, ['options' => ['min_range' => 0]]);
                $failed = filter_var($input['failed'] ?? null, FILTER_VALIDATE_INT, ['options' => ['min_range' => 0]]);
                if (false === $passed || false === $failed || 0 === $passed) {
                    throw new Refused('Enter how many tests passed and failed. At least one test must have run.');
                }
                if ($failed > 0) {
                    throw new Refused(sprintf('%d test%s failed, so this cannot move to Deploy.', $failed, 1 === $failed ? '' : 's'));
                }
                $this->testsPassed = $passed;
                break;
            case Stage::Deploy:
                $line = $text('docLine');
                if ('' === $line) {
                    throw new Refused('No release without documentation: write one line on what changed for the user.');
                }
                if (mb_strlen($line) > self::DOC_LINE_MAX) {
                    throw new Refused(sprintf('Keep the documentation line to %d characters. This one is %d.', self::DOC_LINE_MAX, mb_strlen($line)));
                }
                $this->app->addChange($today, $line);
                break;
            case Stage::Live:
                throw new Refused('This change is already live. Report a new request for further work.');
        }

        $this->stage = $this->stage->next();
    }

    public function logHours(float $hours): void
    {
        $this->hours += $hours;
    }

    public function getId(): ?int
    {
        return $this->id;
    }

    public function getStage(): Stage
    {
        return $this->stage;
    }

    public function getAcceptance(): ?string
    {
        return $this->acceptance;
    }

    public function getBranch(): ?string
    {
        return $this->branch;
    }

    public function getTestsPassed(): ?int
    {
        return $this->testsPassed;
    }

    public function getHours(): float
    {
        return $this->hours;
    }
}
