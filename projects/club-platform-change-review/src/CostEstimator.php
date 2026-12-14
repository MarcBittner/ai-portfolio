<?php
declare(strict_types=1);

namespace Club;

final class CostEstimator
{
    private const RPS_PER_TASK = 40;
    private const TASK_VCPU = 0.5;
    private const TASK_GB = 1.0;

    /**
     * @param array<string, mixed> $s one side of a scenario
     * @return array<string, mixed>
     */
    public function estimate(array $s, bool $cache = false, bool $savingsPlan = false): array
    {
        $hit = $cache ? max((float) $s['cache_hit'], 0.8) : (float) $s['cache_hit'];
        $dbQps = $s['peak_rps'] * $s['queries_per_request'] * (1 - $hit);
        $tasks = max(2, (int) ceil($s['peak_rps'] / self::RPS_PER_TASK) + 1);
        $rdsClass = $this->pickRds($dbQps);
        [$rdsHour] = Pricing::RDS_MYSQL[$rdsClass];
        $azFactor = !empty($s['multi_az']) ? 2 : 1;
        $regions = !empty($s['standby_region']) ? 2 : 1;

        $lines = [];
        $lines['ECS Fargate tasks (' . $tasks . ' x 0.5 vCPU / 1 GB)'] =
            $tasks * (self::TASK_VCPU * Pricing::FARGATE_VCPU_HOUR + self::TASK_GB * Pricing::FARGATE_GB_HOUR) * Pricing::HOURS;
        $lines['Application load balancer'] =
            (Pricing::ALB_HOUR + max(1, $s['peak_rps'] / 25) * Pricing::ALB_LCU_HOUR) * Pricing::HOURS;
        $lines['RDS MySQL ' . $rdsClass . ($azFactor === 2 ? ' Multi-AZ' : '')] =
            $rdsHour * $azFactor * Pricing::HOURS;
        $lines['RDS storage gp3 (' . $s['storage_gb'] . ' GB' . ($azFactor === 2 ? ' x2' : '') . ')'] =
            $s['storage_gb'] * $azFactor * Pricing::GP3_GB_MONTH;
        if ($cache) {
            $lines['ElastiCache for Redis (2 nodes)'] = 2 * Pricing::CACHE_NODE_HOUR * Pricing::HOURS;
        }
        $lines['NAT gateway (1 AZ)'] = Pricing::NAT_HOUR * Pricing::HOURS + $s['transfer_gb'] * 0.25 * Pricing::NAT_GB;
        $lines['Internet data transfer (' . $s['transfer_gb'] . ' GB)'] = $s['transfer_gb'] * Pricing::TRANSFER_GB;

        $compute = array_sum(array_filter(
            $lines,
            static fn (string $k): bool => str_starts_with($k, 'ECS') || str_starts_with($k, 'RDS MySQL'),
            ARRAY_FILTER_USE_KEY,
        ));
        $total = array_sum($lines) * $regions;
        $discount = $savingsPlan ? $compute * $regions * Pricing::SAVINGS_PLAN_DISCOUNT : 0.0;
        if ($regions === 2) {
            $lines['Standby region (same stack, repeated)'] = array_sum($lines);
        }

        return [
            'lines' => array_map(static fn (float $v): float => round($v, 2), $lines),
            'tasks' => $tasks,
            'db_qps' => (int) round($dbQps),
            'rds_class' => $rdsClass,
            'savings_plan_discount' => round($discount, 2),
            'monthly_total' => round($total - $discount, 2),
        ];
    }

    public function pickRds(float $qps): string
    {
        foreach (Pricing::RDS_MYSQL as $class => [, $max]) {
            if ($qps <= $max) {
                return $class;
            }
        }
        return array_key_last(Pricing::RDS_MYSQL);
    }

    /** @return array<string, mixed> */
    public function compare(string $scenarioId, bool $cache, bool $savingsPlan): array
    {
        $all = Scenarios::all();
        if (!isset($all[$scenarioId])) {
            throw new \InvalidArgumentException('unknown scenario: ' . $scenarioId);
        }
        $sc = $all[$scenarioId];
        $base = $this->estimate($sc['baseline']);
        $prop = $this->estimate($sc['proposed'], $cache, $savingsPlan);
        $uncachedProp = $this->estimate($sc['proposed']);

        return [
            'scenario' => ['id' => $scenarioId, 'title' => $sc['title'], 'story' => $sc['story']],
            'options' => ['cache' => $cache, 'savings_plan' => $savingsPlan],
            'baseline' => $base,
            'proposed' => $prop,
            'delta_monthly' => round($prop['monthly_total'] - $base['monthly_total'], 2),
            'delta_without_levers' => round($uncachedProp['monthly_total'] - $base['monthly_total'], 2),
        ];
    }
}
