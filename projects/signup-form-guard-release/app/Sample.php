<?php

namespace App;

use Illuminate\Support\Facades\DB;
use Random\Engine\Mt19937;
use Random\Randomizer;

/** Invents one week of signups on 14 customers' forms, and the Monday after it. The same rows every time. */
final class Sample
{
    public const WEEK = '2026-03-02 00:00:00+00';

    public const MONDAY = '2026-03-09 00:00:00+00';

    public const FORMS = [
        1 => 'Bakery newsletter', 'Trail running club', 'Design conference', 'Indie game launch', 'Yoga studio offers', 'Book club letter', 'City food guide',
        'Plant shop', 'Photography course', 'Cycling podcast', 'Language school', 'Coffee roaster', 'Careers webinar', 'Board game store',
    ];

    private Randomizer $r;

    private array $rows = [];

    public function __construct()
    {
        $this->r = new Randomizer(new Mt19937(290));
    }

    /** @return list<array> rows in order of time */
    public function rows(): array
    {
        for ($day = 0; $day < 8; $day++) {
            foreach (array_keys(self::FORMS) as $form) {
                for ($hour = 7; $hour < 23; $hour++) {
                    for ($n = $this->r->getInt(0, 3); $n > 0; $n--) {
                        $this->person($form, $day * 1440 + $hour * 60 + $this->chance() * 60);
                    }
                }
            }
        }
        // One venue network: 170 visitors of a conference sign up, most of them in the breaks.
        foreach ([[2 * 1440 + 600, 25, 60], [2 * 1440 + 750, 45, 70], [2 * 1440 + 910, 25, 40]] as [$from, $long, $people]) {
            for ($n = 0; $n < $people; $n++) {
                $this->person(3, $from + $this->chance() * $long, 'venue-wifi', 0.8);
            }
        }
        for ($n = 0; $n < 260; $n++) {
            $this->person(4, 3 * 1440 + 900 + $this->chance() * 170, null, 0.8);
        }
        $this->simpleBots(2, 5 * 1440 + 120, 260);
        $this->simpleBots(14, 6 * 1440 + 190, 190);
        $this->listCheck(9, 4 * 1440 + 70, 250);
        for ($n = 0; $n < 46; $n++) {
            $this->bomb("target-$n", $this->r->getInt(4 * 1440 + 1080, 7 * 1440 - 60));
        }
        // Monday: a webinar in a lecture hall, and three of last week's attacks again.
        for ($n = 0; $n < 130; $n++) {
            $this->person(13, 7 * 1440 + 605 + $this->chance() * 75, 'campus-wifi', 0.8);
        }
        $this->simpleBots(2, 7 * 1440 + 130, 80);
        $this->listCheck(9, 7 * 1440 + 200, 90);
        for ($n = 0; $n < 12; $n++) {
            $this->bomb("monday-target-$n", $this->r->getInt(7 * 1440 + 60, 8 * 1440 - 90));
        }
        usort($this->rows, fn ($a, $b) => $a['at'] <=> $b['at']);
        $start = strtotime(self::WEEK);

        return array_map(fn ($row, $i) => ['id' => $i + 1, ...$row, 'at' => gmdate('Y-m-d H:i:s+00', $start + $row['at'])], $this->rows, array_keys($this->rows));
    }

    public static function store(): void
    {
        DB::table('forms')->insert(array_map(fn ($id, $name) => compact('id', 'name'), array_keys(self::FORMS), self::FORMS));
        foreach (array_chunk((new self)->rows(), 1000) as $rows) {
            DB::table('signups')->insert($rows);
        }
        Features::build('signups', 'sample_features', self::MONDAY);
        DB::statement('CREATE INDEX ON sample_features (at)');
    }

    private function chance(): float
    {
        return $this->r->getInt(0, 999_999) / 1_000_000;
    }

    private function add(int $form, float $minute, string $network, string $address, float $seconds, bool $hidden, string $outcome): void
    {
        $this->rows[] = [
            'at' => (int) round($minute * 60), 'form' => $form, 'network' => $network, 'address' => $address, 'seconds' => round($seconds, 1), 'hidden' => $hidden,
            'outcome' => $outcome, 'answered_after' => $outcome === 'confirmed' ? $this->r->getInt(1, 14) : null,
        ];
    }

    private function person(int $form, float $minute, ?string $network = null, float $confirms = 0.73): void
    {
        $x = $this->chance();
        $outcome = $x < $confirms ? 'confirmed' : ($x < $confirms + 0.011 ? 'bounced' : ($x < $confirms + 0.0118 ? 'complained' : 'none'));
        // Browsers that fill forms in are quick, and a few of them fill the hidden field too.
        $quick = $this->chance() < 0.09;
        $this->add($form, $minute, $network ?? 'home-'.$this->r->getInt(1, 90_000), 'person-'.count($this->rows),
            $quick ? 1.4 + $this->chance() * 4 : 6 + $this->chance() * 40, $quick && $this->chance() < 0.06, $outcome);
    }

    private function simpleBots(int $form, float $minute, int $count): void
    {
        for ($n = 0; $n < $count; $n++) {
            $x = $this->chance();
            $this->add($form, $minute + $n * 0.4 + $this->chance() * 0.3, 'server-'.($form * 10 + $n % 4), 'list-'.count($this->rows),
                0.2 + $this->chance() * 1.1, $this->chance() < 0.93, $x < 0.5 ? 'bounced' : ($x < 0.52 ? 'complained' : 'none'));
        }
    }

    /** Somebody tests a bought list for live addresses, slowly and from one server. */
    private function listCheck(int $form, float $minute, int $count): void
    {
        for ($n = 0; $n < $count; $n++) {
            $x = $this->chance();
            $this->add($form, $minute + $n * 1.25 + $this->chance() * 0.6, 'server-7', 'bought-'.count($this->rows), 6 + $this->chance() * 7, false, $x < 0.68 ? 'bounced' : ($x < 0.7 ? 'complained' : 'none'));
        }
    }

    /** One victim's address goes into many forms from many networks, so that their inbox drowns. */
    private function bomb(string $victim, float $minute): void
    {
        $forms = array_slice($this->r->shuffleArray(array_keys(self::FORMS)), 0, $this->r->getInt(10, 13));
        foreach ($forms as $n => $form) {
            $this->add($form, $minute + $n * 1.7 + $this->chance(), 'proxy-'.$this->r->getInt(1, 90_000), $victim, 5 + $this->chance() * 16, false,
                $this->chance() < ($n < 2 ? 0.01 : 0.11) ? 'complained' : 'none');
        }
    }
}
