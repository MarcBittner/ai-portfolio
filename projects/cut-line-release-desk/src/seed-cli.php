<?php

declare(strict_types=1);

require __DIR__ . '/../vendor/autoload.php';

Desk\Seed::run(Desk\Db::connect((string) getenv('DATABASE_URL')));
