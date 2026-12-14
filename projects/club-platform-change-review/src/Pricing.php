<?php
declare(strict_types=1);

namespace Club;

/** Approximate us-east-1 on-demand list prices (USD). Labelled approximate in the UI; not a quote. */
final class Pricing
{
    public const HOURS = 730;
    public const FARGATE_VCPU_HOUR = 0.04048;
    public const FARGATE_GB_HOUR = 0.004445;
    public const ALB_HOUR = 0.0225;
    public const ALB_LCU_HOUR = 0.008;
    public const GP3_GB_MONTH = 0.115;
    public const TRANSFER_GB = 0.09;
    public const NAT_HOUR = 0.045;
    public const NAT_GB = 0.045;
    public const SAVINGS_PLAN_DISCOUNT = 0.30;

    /** class => [hourly, max sustained qps, label] */
    public const RDS_MYSQL = [
        'db.r6g.large' => [0.26, 800, '2 vCPU / 16 GB'],
        'db.r6g.xlarge' => [0.52, 2000, '4 vCPU / 32 GB'],
        'db.r6g.2xlarge' => [1.04, 4500, '8 vCPU / 64 GB'],
        'db.r6g.4xlarge' => [2.08, 9000, '16 vCPU / 128 GB'],
        'db.r6g.8xlarge' => [4.16, 18000, '32 vCPU / 256 GB'],
    ];

    public const CACHE_NODE_HOUR = 0.206;
    public const CACHE_NODE_QPS = 60000;
}
