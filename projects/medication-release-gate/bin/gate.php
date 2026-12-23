<?php

// Pipeline entry point: exits 1 when the release or the environments block it.
$root = dirname(__DIR__);
require "$root/vendor/autoload.php";

$gate = new Gate\Gate($root);
$result = $gate->check($argv[1] ?? '', (new Gate\Environments("$root/infra"))->findings());
foreach ($result['blockers'] as $b) {
    echo "{$b['id']}: {$b['text']}\n";
}
echo $result['passed'] ? "PASS\n" : "BLOCKED\n";
exit($result['passed'] ? 0 : 1);
