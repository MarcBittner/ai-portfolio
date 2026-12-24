<?php

namespace Tests;

use App\Bench\Samples;
use App\Review\Review;
use PHPUnit\Framework\Attributes\DataProvider;

/** The simulator reads the code. The bench runs it. They have to agree on every row. */
class RealRunTest extends TestCase
{
    public static function samples(): array
    {
        $out = [];
        foreach (['SendOrders1', 'SendOrders2', 'SendOrders3', 'RefundOrders1', 'RefundOrders2'] as $id) {
            $out[$id] = [$id, []];
        }

        return $out + [
            'SendOrders1 with a unique index' => ['SendOrders1', ['tables' => 'wallet_entries: 10 rows, unique order_id']],
            'SendOrders2 with a unique index' => ['SendOrders2', ['tables' => 'wallet_entries: 10 rows, unique order_id']],
            'SendOrders3 with a unique index' => ['SendOrders3', ['tables' => 'wallet_entries: 10 rows, unique order_id']],
        ];
    }

    #[DataProvider('samples')]
    public function test_predicted_and_measured_counts_agree(string $id, array $facts): void
    {
        $measured = Samples::measure($id, $this->facts($facts));
        $rows = 0;
        foreach (Review::of(Samples::code($id), $this->facts($facts))['jobs'] as $n => $job) {
            if ($measured[$n] === null) {
                continue;
            }
            foreach ($job['scenarios'] as $i => $s) {
                $this->assertSame($s['counts'], $measured[$n][$i], "{$job['name']} {$s['kind']} {$s['after']}");
                $rows++;
            }
        }
        $this->assertGreaterThan(3, $rows);
    }
}
