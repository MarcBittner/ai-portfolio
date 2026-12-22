<?php

declare(strict_types=1);

require __DIR__ . '/../vendor/autoload.php';

(new Matcher\Store(new PDO('sqlite:' . (getenv('DB_PATH') ?: '/tmp/receipts.db'))))->reset();
